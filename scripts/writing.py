"""Render authored, short action cues in different prompt formats. No API calls."""

import json
import re

if __package__:
    from .contracts import asset_tags, seconds, text, timecode, timeline_offset
    from .profiles import PROFILES
else:
    from contracts import asset_tags, seconds, text, timecode, timeline_offset
    from profiles import PROFILES


def dialogue(shot):
    return sorted(
        (e for e in shot.get("beats", []) if e.get("line")), key=lambda e: e["at"]
    )


def audio_sheet(data, window=None):
    """Lock a voice track to programme time, independent of generation splits."""
    lines = []
    for i, shot in enumerate(data["shots"], data.get("first_shot", 1)):
        if window and not window[0] <= shot["start"] < window[1]:
            continue
        origin = timeline_offset(data) + shot["start"]
        if shot.get("sound"):
            lines.append(f"镜{i} {timecode(origin)}　{shot['sound']}")
        for e in dialogue(shot):
            t = origin + e["at"]
            source = "实测" if e.get("measured") else "估时"
            voice = e.get("speaker", "说话人待核")
            lines.append(
                f"镜{i} {timecode(t)}–{timecode(t + e['seconds'])} {source}　{voice}（{e.get('what', '语气待核')}）“{e['line']}”"
            )
    return "\n".join(lines)


def describe(state):
    return "，".join(f"{key}{value}" for key, value in state.items())


def wan_references(prompt, bindings, notes):
    """Translate explicit project IDs to per-media API order outside spoken lines."""
    used = set(asset_tags(prompt))
    if not used:
        return prompt
    if bindings is None or any(label.startswith("{{") for label in bindings):
        raise ValueError(
            "万相 3.0 需按上传顺序填写有类型的 bindings，无法从全局编号或 Mixed 推断"
        )
    labels = {}
    for kind, name in (("图片", "图"), ("视频", "视频"), ("音频", "音频")):
        ordered = [x for x in bindings if x.startswith("@" + kind)]
        labels.update((tag, f"{name}{i}") for i, tag in enumerate(ordered, 1))

    def replace(match):
        tag = match.group()
        if tag.startswith("“"):
            return tag
        return labels["".join(tag.split())]

    output = re.sub(r"“[^”]*”|@(?:图片|音频|视频)\s*[0-9]+", replace, prompt)
    notes.append(
        "万相单次顺序，请在提交时复查 "
        + "，".join(f"{k} → {v}" for k, v in labels.items() if k in used)
    )
    return output


def adapt(data, shots, profile, entry=""):
    """Render the authored cues. A compact version never crops a locked line."""
    mode = PROFILES[profile].writing
    english = mode == "english"
    visual = english or mode == "motion" or profile == "gen4.5-t2v"
    if english:
        intro = data.get("style_en")
    elif visual:
        intro = data.get("style_visual", data.get("style_short"))
    else:
        intro = data.get("style_short")
    if not text(intro) and mode != "motion":
        raise ValueError(
            "请补 style_en（英文）或 style_short（中文简述），不自动翻译或截断"
        )
    lines = []
    if mode != "motion":
        lead = shots[0].get("entry_en") if english else entry
        prefix = "" if not lead else " " + lead if english else "起幅，" + lead + "。"
        lines.append(intro + prefix)
    multi = []
    start = shots[0]["start"]
    for i, s in enumerate(shots, 1):
        a, b = seconds(s["start"] - start), seconds(s["end"] - start)
        field = (
            "visual_en"
            if english
            else "motion"
            if visual and s.get("motion")
            else "short"
        )
        cue = s.get(field)
        if not text(cue):
            raise ValueError(
                f"起点 {s['start']} 秒的镜头缺 {field}，请写可独立理解的动作句"
            )
        if not visual:
            for e in dialogue(s):
                if not text(e.get("speaker")) or not text(e.get("what")):
                    raise ValueError("带对白的模型稿需指定 speaker 和 what")
                person = f"{e['speaker']}（{e['what']}）"
                if profile.startswith("omni-"):
                    cue += person + "说: " + e["line"] + " "
                else:
                    cue += person + "“" + e["line"] + "”"
                if "hold" in e:
                    cue += f"说完留 {seconds(e['hold'])} 秒，不切镜、不接话。"
                cue += e.get("reaction", "")
            cue += s.get("sound_short", s.get("sound", ""))
            if i == len(shots):
                cue += s.get("exit_short", "")
        cue = cue.strip()
        if mode == "multiprompt":
            if i == 1:
                cue = lines[0] + cue
            if not 3 <= len(cue) <= 512:
                raise ValueError(
                    f"第 {s['start']:g} 秒的分镜 prompt 为 {len(cue)} 字符，需在 3–512 之内"
                )
            span = s["end"] - s["start"]
            if abs(span - round(span)) > 1e-6:
                raise ValueError("自定义分镜的 duration 需为整数秒")
            multi.append({"duration": round(span), "prompt": cue})
        elif mode == "timed":
            lines.append(f"镜头{i} [{a}–{b}秒] {cue}")
        elif mode == "order":
            span = seconds(s["end"] - s["start"])
            lines.append(f"镜头{i}（约{span}秒）　{cue}")
        elif english:
            lines.append(("Cut. " if i > 1 else "") + cue)
        else:
            lines.append(("切到下一镜，" if i > 1 else "") + cue)
    if multi:
        if len(multi) > PROFILES[profile].max_shots:
            raise ValueError("每段最多 6 镜")
        return json.dumps(
            {"providerSettings": {"shotType": "customize", "multiPrompt": multi}},
            ensure_ascii=False,
            indent=2,
        ), False
    result = ("\n" if mode in ("timed", "order") else " ").join(lines)
    return result, visual
