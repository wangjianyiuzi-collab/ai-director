"""Five sections for an authored, timed Chinese prompt. No provider requests."""

import re

if __package__:
    from .contracts import asset_list, seconds, text
else:
    from contracts import asset_list, seconds, text


def settings(data, profile, length):
    """Return only known UI settings. Never copy arbitrary provider configuration."""
    result = {"seconds": round(length, 6)}
    if profile:
        result["profile"] = profile
    if "ratio" in data:
        if not re.fullmatch(r"[1-9][0-9]*:[1-9][0-9]*", data["ratio"]):
            raise ValueError("ratio 请写成正整数宽高比，如 16:9")
        result["ratio"] = data["ratio"]
    return result


def inputs(data):
    active = asset_list(data)
    roles = data.get("asset_roles", {})
    if set(active) != set(roles) or not all(text(role) for role in roles.values()):
        raise ValueError("asset_roles 需为本次每项素材写明用途，逐项匹配有效编号")
    if not active:
        return "纯文本生成。"
    return "。".join(f"{key} {roles[key].rstrip('。')}" for key in active) + "。"


def cue_text(beat):
    if not text(beat.get("what")):
        raise ValueError("执行稿的每一拍都需写 what，避免模型猜动作")
    if "line" not in beat:
        return beat["what"].rstrip("。") + "。"
    if not text(beat.get("speaker")):
        raise ValueError("对白缺少 speaker")
    words = beat["speaker"] + "（" + beat["what"] + "）{" + beat["line"] + "}"
    if "hold" in beat:
        words += f"说完留 {seconds(beat['hold'])} 秒，镜头不切，没人接话。"
    return words


def execution_prompt(data, shots, entry, end_state, notes):
    """All times derive from the current generation, never from an earlier split."""
    start = shots[0]["start"]
    length = seconds(shots[-1]["end"] - start)
    first = shots[0].get("first_frame") or shots[0].get("camera")
    if not text(first):
        raise ValueError("缺少起幅机位，请写 first_frame 或 camera")
    lines = [
        "## 1. 输入素材与 0 秒画面",
        inputs(data) + first.rstrip("。") + "。" + entry + "。",
        "",
        "## 2. 主体、空间与表演",
        f"本段 {length} 秒，共 {len(shots)} 镜。{data['style']}",
        "",
        "## 3. 镜头、动作与同期声",
    ]
    steps = []
    for i, shot in enumerate(shots, 1):
        if not shot.get("beats") or not all(
            text(shot.get(k)) for k in ("camera", "sound", "action")
        ):
            raise ValueError(f"段内镜{i} 需写 camera、action、sound 和 beats")
        if not shot.get("in") or not shot.get("out"):
            raise ValueError(f"段内镜{i} 缺少首尾状态，无法交接")
        if not text(shot.get("purpose")):
            notes.append("有镜头未写 purpose，复核观众从该镜看懂了什么")
        a, b = shot["start"] - start, shot["end"] - start
        lines.extend(
            [
                "",
                f"镜{i}　{seconds(a)}–{seconds(b)} 秒",
                f"构图／运镜　{shot['camera']}",
                f"画面　{shot['action']}",
            ]
        )
        for beat in sorted(shot["beats"], key=lambda e: e["at"]):
            left = a + beat["at"]
            right = left + beat["seconds"]
            lines.append(f"{seconds(left)}–{seconds(right)} 秒　{cue_text(beat)}")
        lines.append(f"声音　{shot['sound']}")
        if i < len(shots):
            transition = shots[i].get("transition") or "切至下一镜"
            steps.append(f"{seconds(b)} 秒，{transition.rstrip('。')}。")
    tail = shots[-1].get("exit_short") or ""
    constraint = data.get("constraints") or "保持人物、道具和光向连续，按指定顺序表演。"
    lines.extend(
        [
            "",
            "## 4. 转场与尾态",
            "".join(steps) + "收尾时，" + end_state + "。" + tail,
            "",
            "## 5. 一致性与限制",
            constraint,
        ]
    )
    result = "\n".join(lines)
    # Ignore valid library tags. Every remaining brace pair must be one
    # scheduled utterance, even when the shot was meant to be silent.
    expected = [
        e["line"]
        for s in shots
        for e in sorted(s["beats"], key=lambda event: event["at"])
        if e.get("line")
    ]
    without_tags = re.sub(r"\{\{\s*Mixed\s+[0-9]+\s*\}\}", "", result)
    marked = re.compile(r"\{([^{}\r\n]+)\}")
    if marked.findall(without_tags) != expected or re.search(
        r"[{}]", marked.sub("", without_tags)
    ):
        raise ValueError("对白标记新增、重复、嵌套或顺序有误，请仅在 line 中保留原词")
    return result
