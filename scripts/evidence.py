"""Check explicit story evidence and generated text without judging artistic quality."""

import re
import unicodedata
from collections import Counter

if __package__:
    from .contracts import EPS, asset_list, asset_tags, num, text, timeline_offset
else:
    from contracts import EPS, asset_list, asset_tags, num, text, timeline_offset


def clean(value):
    return re.sub(r"[\W_]", "", unicodedata.normalize("NFKC", value)).casefold()


def check_story(p, ids, errors, review):
    if p["scope"] == "excerpt":
        review.append("局部片段，整集规则待核")
        return
    total = p["duration"]

    def anchor(event, label):
        if "at" not in event:
            raise ValueError(label + " 缺 at")
        t = num(event["at"])
        key = event.get("beat")
        if key is not None:
            if key not in ids or not ids[key][0] - EPS <= t <= ids[key][1] + EPS:
                errors.append(f"{label} {t:g} 秒未落在所引动作 {key} 内")
        return t

    hook = p.get("hook", {})
    if not text(hook.get("what")) or anchor(hook, "钩子") > min(3, total) + EPS:
        errors.append("前3秒钩子缺失或过晚")
    for key, limit, label in (("emotion", 30, "情绪波动"), ("turn", 90, "逆转")):
        events = [anchor(e, label) for e in p.get(key, []) if text(e.get("what"))]
        if any(t > total + EPS for t in events):
            errors.append(label + " 超出全片范围")
        if total >= limit and not events:
            errors.append(f"缺{label}，首个时间点应不晚于 {limit} 秒")
        times = [0] + sorted(events) + [total]
        for a, b in zip(times, times[1:]):
            if b - a > limit + EPS and events:
                errors.append(
                    f"{label} {a:g}–{b:g} 秒间隔 {b - a:g} 秒，超过 {limit} 秒"
                )
        if len(set(events)) != len(events):
            review.append(label + " 重复使用同一时间点")
    if "wins" not in p:
        review.append("未列胜利场次")
    for w in p.get("wins", []):
        if not all(text(w.get(k)) for k in ("gain", "cost", "impact")):
            errors.append("胜利缺少所得、代价或后果")
        for key in ("gain_beat", "cost_beat"):
            if key in w and w[key] not in ids:
                errors.append(f"胜利缺对应动作 {w[key]}")
    if not text(p.get("cliffhanger")) or not clean(p["cliffhanger"]):
        errors.append("缺集尾悬念")
    if "cliffhanger_beat" in p:
        k = p["cliffhanger_beat"]
        if k not in ids or ids[k][0] < p["shots"][-1]["start"] - EPS:
            errors.append("集尾悬念未引用最后一镜的动作")
    predictions = set()
    for item in p.get("deleted", []):
        plot, origin = item.get("plot"), item.get("origin")
        if text(plot) and text(origin) and clean(plot):
            predictions.add(clean(plot))
        if not text(origin) or not re.search("真人|模拟", origin):
            review.append("预测来源需区分真人或模拟")
    if len(predictions) < 5:
        errors.append("去掉重复和标点后，已删走向或预测来源不足五种")


HEADER = re.compile(
    r"【镜(\d+)｜(?:段内|本段)\s*([\d.]+)[–—-]([\d.]+)\s*秒[｜／]全片\s*"
    r"(\d+):([\d.]+)[–—-](\d+):([\d.]+)(?:｜([^】\n]+))?】"
)


def check_prompt(p, errors, review):
    if "prompt" not in p:
        if "chars" in p:
            review.append("未提供正文，无法核查字数")
        return
    prompt = p["prompt"].strip()
    if not prompt:
        errors.append("正文为空")
    if "chars" in p and not p["chars"][0] <= len(prompt) <= p["chars"][1]:
        errors.append(f"正文{len(prompt)}字符越界")
    assets = set(asset_list(p))
    for tag in sorted(set(asset_tags(prompt)) - assets):
        errors.append("缺引用 " + tag)

    headers = list(HEADER.finditer(prompt))
    if prompt.count("【镜") != len(headers):
        errors.append("镜头标题残缺，无法逐镜核查")
    if not headers:
        if any(e.get("line") for s in p["shots"] for e in s.get("beats", [])):
            review.append("自由格式正文，未逐镜核对台词和时间码")
        return
    if len(headers) != len(p["shots"]):
        errors.append("正文镜头数量与时间线不一致")
        return
    offset = timeline_offset(p)
    base = 0
    cuts = p.get("segments", [])
    for i, (m, shot) in enumerate(zip(headers, p["shots"])):
        k, a, b, sm, ss, em, es = m.groups()[:7]
        start, end = shot["start"], shot["end"]
        if any(abs(t - start) <= EPS for t in cuts):
            base = start
        header = (
            float(a),
            float(b),
            int(sm) * 60 + float(ss),
            int(em) * 60 + float(es),
        )
        expected = (start - base, end - base, start + offset, end + offset)
        if (
            int(k) != i + p.get("first_shot", 1)
            or float(ss) >= 60
            or float(es) >= 60
            or any(abs(x - y) > EPS for x, y in zip(header, expected))
        ):
            errors.append(f"镜{i + 1:02d} 正文时间码或镜号与预算不符")
        body = prompt[
            m.end() : headers[i + 1].start() if i + 1 < len(headers) else None
        ]
        lines = [e for e in shot.get("beats", []) if e.get("line")]
        position = 0
        for beat in sorted(lines, key=lambda x: x["at"]):
            line = beat["line"]
            pos = body.find(line, position)
            if pos < 0:
                errors.append(f"镜{i + 1:02d} 台词缺失、改动或顺序错误：{line}")
            else:
                position = pos + len(line)
        if any(
            body.count(line) > n
            for line, n in Counter(e["line"] for e in lines).items()
        ):
            review.append(f"镜{i + 1:02d} 台词可能重复")
