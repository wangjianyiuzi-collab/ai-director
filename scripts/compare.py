"""Compare a submitted shot plan with manually confirmed cuts and cues, offline."""

import argparse
import json

if __package__:
    from .audit import audit
    from .contracts import EPS, num, read_json, text
else:
    from audit import audit
    from contracts import EPS, num, read_json, text


def _clock(take, count):
    fps = num(take["fps"])
    frames = take["frames"]
    cuts = take["cut_frames"]
    last = take.get("black_from", frames)
    if not fps or type(frames) is not int or frames <= 0:
        raise ValueError("fps、frames 应为正数，帧数取整数")
    if type(cuts) is not list or len(cuts) != count - 1:
        raise ValueError("切点个数与分镜不符，先核实增镜、漏镜和片尾黑场")
    boundaries = [0, *cuts, last]
    if any(type(n) is not int for n in boundaries) or last > frames:
        raise ValueError("帧号须为从 0 起算且未越界的整数")
    if any(a >= b for a, b in zip(boundaries, boundaries[1:])):
        raise ValueError("切点须在有效画面内递增")
    return [x / fps for x in boundaries], frames / fps


def _observations(take, beats, duration):
    events = take.get("events", {})
    if not isinstance(events, dict):
        raise ValueError("events 必须是以动作 ID 为键的对象")
    for key, event in events.items():
        if key not in beats or not isinstance(event, dict):
            raise ValueError(f"未知动作或记录格式错误 {key}")
        start, end = num(event["start"]), num(event["end"])
        if start >= end or end > duration + EPS:
            raise ValueError(f"{key} 观察时间须为正时长且位于视频内")
        for name in ("speaker", "line"):
            if name in event and not text(event[name]):
                raise ValueError(f"{key} 的 {name} 应填非空文本，未核实则省略")
    return events


def compare(plan, take):
    report = audit(plan)
    if report["errors"]:
        raise ValueError("、".join(report["errors"]))
    if "plan_id" in plan or "plan_id" in take:
        if not text(plan.get("plan_id")) or take.get("plan_id") != plan["plan_id"]:
            raise ValueError("plan_id 不一致，不能把另一个版本当作实际提交稿")
    shots = plan["shots"]
    clock, duration = _clock(take, len(shots))
    anchors = {}
    for i, shot in enumerate(shots):
        for cue in shot.get("beats", []):
            if not cue.get("id"):
                raise ValueError("复盘需要每一拍都有唯一 id")
            anchors[cue["id"]] = (i, shot["start"] + cue["at"], cue)
    if not anchors:
        raise ValueError("没有可对照的动作")
    events = _observations(take, anchors, duration)
    dialogue = sorted(
        (key for key, (_, _, cue) in anchors.items() if cue.get("line")),
        key=lambda k: anchors[k][1],
    )
    following = dict(zip(dialogue, dialogue[1:]))
    cuts, rows, flags, unknown = [], [], [], []
    first = plan.get("first_shot", 1)
    for i, shot in enumerate(shots):
        span = clock[i + 1] - clock[i]
        if span < 2 - EPS or span > 5 + EPS:
            flags.append(f"镜{first + i} 实际镜长 {span:.3f} 秒超出 2–5 秒")
        cuts.append(
            dict(
                shot=first + i,
                planned_end=shot["end"],
                observed_end=round(clock[i + 1], 4),
                delta=round(clock[i + 1] - shot["end"], 4),
                actual_length=round(span, 4),
            )
        )
    for key, (i, at, cue) in anchors.items():
        if key not in events:
            unknown.append(key)
            continue
        event = events[key]
        left, right = event["start"], event["end"]
        row = dict(
            id=key,
            shot=first + i,
            planned=round(at, 4),
            observed=left,
            delta=round(left - at, 4),
            end_delta=round(right - at - cue["seconds"], 4) or 0.0,
        )
        if left < clock[i] - EPS or right > clock[i + 1] + EPS:
            flags.append(f"{key} 跨出实测镜界，核对是否有意声画错位")
        for before in cue.get("after", []):
            if before not in events:
                unknown.append(f"{before} → {key}")
            elif events[before]["end"] > left + EPS:
                flags.append(f"{key} 早于 {before} 结束")
        if "line" in cue:
            row["line"] = cue["line"]
            for field in ("line", "speaker"):
                if not text(event.get(field)) or not text(cue.get(field)):
                    unknown.append(f"{key}.{field}")
                elif event[field] != cue[field]:
                    flags.append(f"{key} {field} 与提交稿不符")
            row["planned_to_cut"] = round(shots[i]["end"] - at - cue["seconds"], 4)
            remaining = clock[i + 1] - right
            row["actual_to_cut"] = round(remaining, 4)
            if key in following:
                nxt = following[key]
                row["next_line_id"] = nxt
                row["planned_to_next"] = round(anchors[nxt][1] - at - cue["seconds"], 4)
                row["actual_to_next"] = (
                    round(events[nxt]["start"] - right, 4) if nxt in events else None
                )
            if "hold" in cue:
                row["reserved"] = cue["hold"]
                # Round for display only. Eight frames at 24 fps is exactly 1/3 s.
                if remaining + EPS < cue["hold"]:
                    flags.append(
                        f"{key} 句尾至切镜仅 {row['actual_to_cut']:g} 秒，预留 {cue['hold']:g} 秒"
                    )
                for other, item in events.items():
                    if (
                        other != key
                        and anchors[other][2].get("line")
                        and (
                            item["start"] < right + cue["hold"] - EPS
                            and item["end"] > right + EPS
                        )
                    ):
                        flags.append(f"{other} 抢占 {key} 的句后留白")
        rows.append(row)
    return dict(
        plan_id=plan.get("plan_id"),
        target=plan["duration"],
        video_seconds=round(duration, 4),
        black_tail=round(duration - clock[-1], 4),
        cuts=cuts,
        events=rows,
        flags=flags,
        unverified=unknown,
        plan_review=report["review"],
        boundary="正偏差表示晚。切点按恒定帧率和首个新画面帧计算，句尾至切镜只是可用窗口。未标注的表演、音色与效果需看片。",
    )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("plan", help="实际提交时刻表")
    parser.add_argument("take", help="人工确认的恒定帧率视频切点及声画标记")
    args = parser.parse_args()
    try:
        result = compare(read_json(args.plan), read_json(args.take))
    except (ValueError, TypeError, KeyError, IndexError, OverflowError, OSError) as exc:
        parser.error(str(exc))
    print(json.dumps(result, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
