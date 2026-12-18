"""Offline short-drama timeline checks. Seconds relative to the submitted plan."""

import json
import math
import re
import sys
from pathlib import Path


def num(x):
    if type(x) not in (int, float) or not math.isfinite(x) or x < 0:
        raise ValueError("时间必须是非负有限数")
    return x


def audit(p):
    errors = []
    review = []
    eps = 1e-6
    total = num(p["duration"])
    if not total or not p["shots"] or p["scope"] not in ("episode", "excerpt"):
        raise ValueError("检查 scope、duration、shots")

    def gap(a, b):
        return abs(a - b) > eps

    def need(s):
        return isinstance(s, str) and bool(s.strip())

    last = 0
    state = dict(p.get("initial", {}))
    locks = p.get("locks", {})
    for k, v in state.items():
        if k in locks and v != locks[k]:
            errors.append("初始身份冲突 " + k)
    boundaries = [0]
    rows = []
    for i, s in enumerate(p["shots"], 1):
        a, b = num(s["start"]), num(s["end"])
        d = b - a
        name = f"镜{i:02d}"
        if gap(a, last):
            errors.append(name + " 时间断开或重叠")
        if d < 2 - eps or d > 5 + eps:
            errors.append(f"{name} 镜长{d:g}秒越界")
        if not need(s.get("action")):
            review.append(name + " 缺画面")
        for k, v in s.get("in", {}).items():
            if k in state and state[k] != v and not need(s.get("bridge", {}).get(k)):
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
        if "keep_next" in s and type(s["keep_next"]) is not bool:
            raise ValueError("keep_next 应为布尔值")
        for e in events:
            if not isinstance(e.get("uses", []), list):
                raise ValueError("uses 应为数组")
            if not need(e.get("what")):
                review.append(name + " 缺动作说明")
            start = num(e["at"])
            span = num(e["seconds"])
            stop = start + span
            if span <= 0 or stop > d + eps:
                errors.append(name + " 动作或对白超时 " + str(e.get("what", "")))
            if e.get("line") and not e.get("uses"):
                review.append(name + " 未标注发声者")
            if e.get("line") and not e.get("identity"):
                review.append(name + " 未绑定声线")
            for lane in e.get("uses", []):
                for left, right in busy.get(lane, []):
                    if min(right, stop) - max(left, start) > eps:
                        errors.append(name + " 同时占用 " + lane)
                busy.setdefault(lane, []).append((start, stop))
            if e.get("line") and not e.get("measured"):
                chars = len(re.sub(r"[\W_]", "", e["line"]))
                if chars > span * num(p.get("cps", 4)) + eps:
                    review.append(name + " 对白偏紧，需试读")
            for k, v in e.get("identity", {}).items():
                if k not in locks:
                    review.append(name + " 身份未在 locks 登记 " + k)
                if k in locks and v != locks[k]:
                    errors.append(name + " 声线或形象冲突 " + k)
        rows.append(f"{name} {a:06.2f}–{b:06.2f}  {s.get('action', '')}")
        last = b
        boundaries.append(b)
    if gap(last, total):
        errors.append("总时长不符")
    if "segments" in p:
        if not isinstance(p["segments"], list) or not p["segments"]:
            raise ValueError("segments 应为非空数组")
        lo, hi = map(num, p.get("range", [20, 30]))
        if not lo or lo > hi:
            raise ValueError("生成范围无效")
        forbidden = [shot["end"] for shot in p["shots"][:-1] if shot.get("keep_next")]
        last = 0
        for j, b in enumerate(p["segments"], 1):
            b = num(b)
            if b <= last or b > total + eps or all(gap(b, x) for x in boundaries):
                errors.append(f"段{j} 切点不在镜尾")
            if any(not gap(b, x) for x in forbidden):
                errors.append(f"段{j} 拆开了指定连拍镜头")
            if b - last < lo - eps or b - last > hi + eps:
                errors.append(f"段{j} 生成时长越界")
            last = b
        if gap(last, total):
            errors.append("分段未覆盖全片")
    if len(boundaries) > 1 and total < 2:
        errors.append("片段不足2秒")
    if p["scope"] == "episode":
        h = p.get("hook", {})
        if not need(h.get("what")) or num(h["at"]) > min(3, total):
            errors.append("前3秒钩子缺失或过晚")
        for key, limit, label in [("emotion", 30, "情绪波动"), ("turn", 90, "逆转")]:
            times = (
                [0]
                + sorted(num(x["at"]) for x in p.get(key, []) if need(x.get("what")))
                + [total]
            )
            if (
                any(t > total for t in times)
                or max(y - x for x, y in zip(times, times[1:])) > limit + eps
                or (total >= limit and len(times) == 2)
            ):
                errors.append(label + " 时间证据不足")
        if "wins" not in p:
            review.append("未列胜利场次")
        for w in p.get("wins", []):
            if not all(need(w.get(k)) for k in ["gain", "cost", "impact"]):
                errors.append("胜利缺少所得、代价或后果")
        if not need(p.get("cliffhanger")):
            errors.append("缺集尾悬念")
        pred = {
            x["plot"].strip()
            for x in p.get("deleted", [])
            if need(x.get("plot")) and need(x.get("origin"))
        }
        if len(pred) < 5:
            errors.append("已删走向或预测来源不足五种")
    else:
        review.append("局部片段，整集规则待核")
    if "chars" in p and "prompt" not in p:
        review.append("未提供正文，无法核查字数")
    if "prompt" in p:
        n = len(p["prompt"].strip())
        if "chars" in p and not p["chars"][0] <= n <= p["chars"][1]:
            errors.append(f"正文{n}字符越界")
        for tag in set(re.findall(r"@(?:图片|音频|视频)\s*\d+", p["prompt"])):
            if re.sub(r"\s+", "", tag) not in p.get("assets", []):
                errors.append("缺引用 " + tag)
    return dict(
        seconds=total,
        shots=len(rows),
        errors=errors,
        review=review,
        board=rows,
        boundary="仅核对申报数据。语义、表演、预测是否实删、实际画音须人工验收。",
    )


if __name__ == "__main__":
    try:
        src = sys.argv[1]
        result = audit(
            json.loads(
                sys.stdin.read() if src == "-" else Path(src).read_text(encoding="utf8")
            )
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
