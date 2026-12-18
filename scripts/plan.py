"""Plan the fewest generation segments without changing the shot timeline."""

import argparse
import json
import sys
from pathlib import Path

if __package__:
    from .audit import audit, num
else:
    from audit import audit, num


def plan(data, minimum, maximum):
    lo, hi = num(minimum), num(maximum)
    if not lo or lo > hi:
        raise ValueError("请提供 0 < 最短时长 <= 最长时长")
    # Previous cuts can be replaced. All non-segmentation checks still apply.
    base = dict(data)
    base.pop("segments", None)
    base["range"] = [lo, hi]
    report = audit(base)
    if report["errors"]:
        raise ValueError("先修复时间线：" + "、".join(report["errors"]))
    ends = [0] + [shot["end"] for shot in data["shots"]]
    # At each boundary keep the least number of segments, then the least
    # sum of squared lengths (equivalent to minimum variance for fixed count).
    costs = {0: (0, 0)}
    prev = {}
    eps = 1e-6
    for i in range(1, len(ends)):
        if i < len(ends) - 1 and data["shots"][i - 1].get("keep_next"):
            continue
        for j in reversed(range(i)):
            span = ends[i] - ends[j]
            if span > hi + eps:
                break
            if span < lo - eps or j not in costs:
                continue
            count, squares = costs[j]
            candidate = (count + 1, squares + span * span)
            if i not in costs or candidate < costs[i]:
                costs[i] = candidate
                prev[i] = j
    i = len(ends) - 1
    if i not in prev:
        raise ValueError("没有满足时长和连拍要求的镜尾组合，请检查范围或重排镜头")
    cuts = []
    while i:
        cuts.append(ends[i])
        i = prev[i]
    base["segments"] = cuts[::-1]
    checked = audit(base)
    if checked["errors"]:
        raise ValueError("、".join(checked["errors"]))
    return {k: base[k] for k in ("range", "segments")} | {"review": checked["review"]}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("path", help="时间线 JSON 或 -")
    parser.add_argument("--seconds", nargs=2, type=float, metavar=("MIN", "MAX"))
    opts = parser.parse_args()
    try:
        raw = (
            sys.stdin.read()
            if opts.path == "-"
            else Path(opts.path).read_text(encoding="utf8")
        )
        data = json.loads(raw)
        result = plan(data, *(opts.seconds or data.get("range", [20, 30])))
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
