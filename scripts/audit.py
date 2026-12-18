"""Offline short-drama timeline checks. Seconds relative to the submitted plan."""

import argparse
import json
import re
import sys

if __package__:
    from .contracts import (
        EPS,
        allowed,
        asset_list,
        limits,
        num,
        read_json,
        text,
        validate,
    )
    from .evidence import check_prompt, check_story
    from .profiles import add_profile_arguments, apply_options, profile_checks
else:
    from contracts import (
        EPS,
        allowed,
        asset_list,
        limits,
        num,
        read_json,
        text,
        validate,
    )
    from evidence import check_prompt, check_story
    from profiles import add_profile_arguments, apply_options, profile_checks


def check_dialogue(e, locks, cps, name, errors, review):
    identity = e.get("identity", {})
    mouths = [k[:-1] for k in e.get("uses", []) if k.endswith("嘴")]
    speaker = e.get("speaker") or (mouths[0] if len(mouths) == 1 else None)
    if not speaker:
        review.append(name + " 未标注说话人")
    elif mouths and (speaker not in mouths or len(mouths) > 1):
        errors.append(name + " 说话人与嘴部动作不符")
    if not e.get("uses"):
        review.append(name + " 未标注发声资源")
    if not identity:
        review.append(name + " 未绑定声线")
    elif speaker:
        key = speaker + "声线"
        voices = [k for k in identity if k.endswith("声线")]
        if (key in locks or voices) and voices != [key]:
            errors.append(f"{name} 说话人 {speaker} 与所用声线不符")
    if not e.get("measured"):
        count = len(re.sub(r"[\W_]", "", e["line"]))
        if count > e["seconds"] * cps + EPS:
            review.append(
                f"{name} 对白偏紧，{count}字分配{e['seconds']:g}秒，按估速约需{count / cps:.2f}秒，请试读"
            )


def check_cuts(p, errors):
    cuts = p["segments"]
    if not cuts:
        raise ValueError("segments 应为非空数组")
    lo, hi = limits(p)
    lengths = p.get("lengths", [])
    ends = {round(s["end"], 6): s for s in p["shots"]}
    positions = {round(s["end"], 6): i for i, s in enumerate(p["shots"], 1)}
    prev = 0
    previous_shot = 0
    for i, t in enumerate(cuts, 1):
        t = num(t)
        shot = ends.get(round(t, 6))
        if t <= prev or t > p["duration"] + EPS or shot is None:
            errors.append(f"段{i} 切点 {t:g} 秒不在有效镜尾")
        elif shot.get("keep_next") and t < p["duration"] - EPS:
            errors.append(f"段{i} 拆开了指定连拍镜头")
        if shot is not None:
            current_shot = positions[round(t, 6)]
            if "max_shots" in p and current_shot - previous_shot > p["max_shots"]:
                errors.append(f"段{i} 超过每段最多 {p['max_shots']} 镜")
            previous_shot = current_shot
        if not allowed(t - prev, lo, hi, lengths):
            errors.append(f"段{i} 生成时长越界，{t - prev:g} 秒不在可选时长内")
        prev = t
    if abs(prev - p["duration"]) > EPS:
        errors.append("分段未覆盖全片")
    for end, shot in ends.items():
        if shot.get("cut_after") and all(abs(t - end) > EPS for t in cuts):
            errors.append(f"漏掉强制分段 {end:g} 秒")


def audit(p, *, replan=False):
    errors = []
    review = []
    validate(p)
    total = p["duration"]
    ids = {}
    dependencies = []

    def gap(a, b):
        return abs(a - b) > EPS

    last = 0
    state = dict(p.get("initial", {}))
    locks = p.get("locks", {})
    for k, v in state.items():
        if k in locks and v != locks[k]:
            errors.append("初始身份冲突 " + k)
    rows = []
    for i, s in enumerate(p["shots"], 1):
        a, b = num(s["start"]), num(s["end"])
        d = b - a
        name = f"镜{i:02d}"
        if gap(a, last):
            errors.append(name + " 时间断开或重叠")
        if d < 2 - EPS or d > 5 + EPS:
            errors.append(f"{name} 镜长{d:g}秒越界")
        if not text(s.get("action")):
            review.append(name + " 缺画面")
        for k, v in s.get("in", {}).items():
            if k in state and state[k] != v and not text(s.get("bridge", {}).get(k)):
                errors.append(f"{name} 连戏 {k} {state[k]}→{v} 缺过渡")
            state[k] = v
        for key in ["in", "out"]:
            for k, v in s.get(key, {}).items():
                if k in locks and v != locks[k]:
                    errors.append(name + " 身份冲突 " + k)
        if not s.get("in") or not s.get("out"):
            review.append(name + " 首尾状态不全")
        state.update(s.get("out", {}))
        busy = {}
        events = s.get("beats", [])
        if not events:
            review.append(name + " 缺表演预算")
        # A reserved reaction stays in this shot. A look or prop movement
        # may overlap it, a second speaker or a cut cannot consume it.
        for cue in events:
            if "hold" not in cue:
                continue
            end = num(cue["at"]) + num(cue["seconds"])
            until = end + cue["hold"]
            if until > d + EPS:
                errors.append(f"{name} 句后留白超出镜尾 {until - d:g} 秒")
            for other in events:
                if other is cue or not other.get("line"):
                    continue
                left = num(other["at"])
                if left < until - EPS and left + num(other["seconds"]) > end + EPS:
                    errors.append(
                        f"{name} {other['line']} 抢占了 {cue['line']} 的句后留白"
                    )
        for e in events:
            if not text(e.get("what")):
                review.append(name + " 缺动作说明")
            start = num(e["at"])
            span = num(e["seconds"])
            stop = start + span
            if span <= 0 or stop > d + EPS:
                errors.append(name + " 动作或对白超时 " + str(e.get("what", "")))
            if "id" in e:
                if e["id"] in ids:
                    errors.append(f"{name} 动作 ID 重复 {e['id']}")
                ids[e["id"]] = (a + start, a + stop)
            for key in e.get("after", []):
                dependencies.append((name, e.get("what", ""), a + start, key))
            if e.get("line"):
                check_dialogue(e, locks, p.get("cps", 4), name, errors, review)
            lanes = set(e.get("uses", []))
            if e.get("speaker") and e.get("line"):
                lanes.add(e["speaker"] + "嘴")
            for lane in sorted(lanes):
                for left, right in busy.get(lane, []):
                    if min(right, stop) - max(left, start) > EPS:
                        errors.append(name + " 同时占用 " + lane)
                busy.setdefault(lane, []).append((start, stop))
            for k, v in e.get("identity", {}).items():
                if k not in locks:
                    review.append(name + " 身份未在 locks 登记 " + k)
                if k in locks and v != locks[k]:
                    errors.append(name + " 声线或形象冲突 " + k)
        rows.append(f"{name} {a:06.2f}–{b:06.2f}  {s.get('action', '')}")
        last = b
    if gap(last, total):
        errors.append("总时长不符")
    for name, action, start, key in dependencies:
        if key not in ids:
            errors.append(f"{name} {action} 找不到前置动作 {key}")
        elif start + EPS < ids[key][1]:
            errors.append(
                f"{name} {action} 开始早于 {key} 结束 {ids[key][1] - start:g} 秒"
            )
    if p["shots"][-1].get("keep_next"):
        if p["scope"] == "episode":
            errors.append("末镜已到集尾，不能要求与下一镜连拍")
        else:
            review.append("末镜仍要求连拍，需与下一片段一起排段")
    if "segments" in p and replan:
        for cut in p["segments"]:
            num(cut)
    if "segments" in p and not replan:
        check_cuts(p, errors)
    check_story(p, ids, errors, review)
    check_prompt(p, errors, review)
    spoken = [e for s in p["shots"] for e in s.get("beats", []) if e.get("line")]
    return dict(
        seconds=total,
        dialogue={
            "estimated": sum(not e.get("measured") for e in spoken),
            "measured": sum(bool(e.get("measured")) for e in spoken),
        },
        shots=len(rows),
        errors=errors,
        review=list(dict.fromkeys(review)),
        board=rows,
        boundary="仅核对申报数据。语义、表演、预测是否实删、实际画音须人工验收。",
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("path", help="时间线 JSON 或 -")
    add_profile_arguments(parser)
    parser.set_defaults(seconds=None, lengths=None)
    opts = parser.parse_args()
    try:
        data = apply_options(read_json(opts.path), opts)
        result = audit(data)
        if opts.profile:
            result["profile"] = opts.profile
            if "segments" not in data:
                result["review"].append("没有 segments，未核对模型生成段时长")
            profile_checks(
                opts.profile,
                asset_list(data),
                data.get("prompt"),
                result["errors"],
                result["review"],
            )
        print(json.dumps(result, ensure_ascii=False, indent=2))
        sys.exit(1 if result["errors"] else 0)
    except (
        ValueError,
        TypeError,
        KeyError,
        IndexError,
        AttributeError,
        OverflowError,
        OSError,
    ) as e:
        print("输入错误", e, file=sys.stderr)
        sys.exit(2)
