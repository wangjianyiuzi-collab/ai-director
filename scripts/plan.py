"""Plan the fewest generation segments without changing the shot timeline."""

import argparse
import json

if __package__:
    from .audit import audit
    from .contracts import EPS, allowed, asset_list, limits, num, read_json
    from .profiles import add_profile_arguments, apply_options, profile_checks
else:
    from audit import audit
    from contracts import EPS, allowed, asset_list, limits, num, read_json
    from profiles import add_profile_arguments, apply_options, profile_checks


def plan(data, minimum, maximum):
    lo, hi = num(minimum), num(maximum)
    if not lo or lo > hi:
        raise ValueError("请提供 0 < 最短时长 <= 最长时长")
    base = dict(data, range=[lo, hi])
    # Retain the original clock for text validation, then replace timing only.
    report = audit(base, replan=True)
    original = base.pop("segments", None)
    base.pop("prompt", None)
    base.pop("chars", None)
    if report["errors"]:
        raise ValueError("先修复时间线：" + "、".join(report["errors"]))
    ends = [0] + [shot["end"] for shot in data["shots"]]
    # At each boundary keep the least number of segments, then the least
    # sum of squared lengths (equivalent to minimum variance for fixed count).
    costs = {0: (0, 0)}
    prev = {}
    eps = EPS
    floor = 0
    lengths = base.get("lengths", [])
    for i in range(1, len(ends)):
        if i < len(ends) - 1 and data["shots"][i - 1].get("keep_next"):
            continue
        first = max(floor, i - base.get("max_shots", i))
        for j in reversed(range(first, i)):
            span = ends[i] - ends[j]
            if span > hi + eps:
                break
            if j not in costs or not allowed(span, lo, hi, lengths):
                continue
            count, squares = costs[j]
            candidate = (count + 1, squares + span * span)
            if i not in costs or candidate < costs[i]:
                costs[i] = candidate
                prev[i] = j
        if data["shots"][i - 1].get("cut_after"):
            floor = i
    i = len(ends) - 1
    if i not in prev:
        last = max(costs)
        at = ends[last]
        valid = [end for end in ends[last + 1 :] if end <= at + hi + eps]
        raise ValueError(
            f"没有满足时长和连拍要求的镜尾组合。最远可排至 {at:g} 秒，"
            f"其后上限内的镜尾为 {valid}。核对固定档位、强制切点与连拍要求，不自动改镜长"
        )
    cuts = []
    while i:
        cuts.append(ends[i])
        i = prev[i]
    base["segments"] = cuts[::-1]
    checked = audit(base)
    if checked["errors"]:
        raise ValueError("、".join(checked["errors"]))
    review = report["review"] + checked["review"]
    if "prompt" in data and (original or [data["duration"]]) != base["segments"]:
        review.append("分段已变化，原正文未拆分。按新段重排时间码再提交")
    result = {
        k: base[k] for k in ("range", "segments", "lengths", "max_shots") if k in base
    }
    result["durations"] = [
        round(b - a, 6) for a, b in zip([0] + result["segments"], result["segments"])
    ]
    result["calls"] = len(result["segments"])
    result["review"] = list(dict.fromkeys(review))
    return result


def arguments(parser):
    add_profile_arguments(parser)
    parser.add_argument("path", help="时间线 JSON 或 -")
    parser.add_argument("--seconds", nargs=2, type=float, metavar=("MIN", "MAX"))
    parser.add_argument(
        "--lengths", nargs="+", type=float, help="可选生成秒数，列出所有允许的值"
    )


def options(data, opts):
    configured = apply_options(data, opts)
    errors, notes = [], []
    profile_checks(opts.profile, asset_list(configured), None, errors, notes)
    if errors:
        raise ValueError("、".join(errors))
    result = plan(configured, *limits(configured))
    if opts.profile:
        result["profile"] = opts.profile
        result["review"].extend(notes)
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    arguments(parser)
    opts = parser.parse_args()
    try:
        result = options(read_json(opts.path), opts)
        print(json.dumps(result, ensure_ascii=False, indent=2))
    except (
        ValueError,
        TypeError,
        KeyError,
        IndexError,
        OverflowError,
        AttributeError,
        OSError,
    ) as exc:
        parser.error(str(exc))
