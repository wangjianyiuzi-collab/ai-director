"""Turn an audited timeline into independently copyable generation prompts."""

import argparse
import json
import sys
from copy import deepcopy

if __package__:
    from .audit import audit
    from .contracts import (
        EPS,
        asset_list,
        asset_tags,
        read_json,
        seconds,
        text,
        timecode,
        timeline_offset,
    )
    from .evidence import HEADER, check_prompt
    from .execution import execution_prompt, settings
    from .plan import arguments, options
    from .profiles import profile_checks
    from .writing import adapt, audio_sheet, describe, wan_references
else:
    from audit import audit
    from contracts import (
        EPS,
        asset_list,
        asset_tags,
        read_json,
        seconds,
        text,
        timecode,
        timeline_offset,
    )
    from evidence import HEADER, check_prompt
    from execution import execution_prompt, settings
    from plan import arguments, options
    from profiles import profile_checks
    from writing import adapt, audio_sheet, describe, wan_references


def body(shot, index):
    if not all(text(shot.get(k)) for k in ("camera", "action", "sound")):
        raise ValueError(
            f"镜{index} 需填写 camera、action、sound。不能用时间表猜测拍法"
        )
    audio = [shot["sound"]]
    actions = []
    for e in sorted(shot.get("beats", []), key=lambda event: event["at"]):
        a, b = seconds(e["at"]), seconds(e["at"] + e["seconds"])
        if e.get("line"):
            if not text(e.get("speaker")) or not text(e.get("what")):
                raise ValueError(f"镜{index} 对白需指定 speaker 和 what")
            audio.append(f"镜内 {a}–{b} 秒，{e['speaker']}（{e['what']}）“{e['line']}”")
            if "hold" in e:
                audio.append(f"句后至少留 {seconds(e['hold'])} 秒不切镜、不接话。")
        elif text(e.get("what")):
            actions.append(f"{a}–{b} 秒　{e['what'].rstrip('。')}。")
    purpose = f"观众此刻知道什么　{shot['purpose']}\n" if shot.get("purpose") else ""
    timing = "\n镜内动作　" + "".join(actions) if actions else ""
    return purpose + (
        f"构图／运镜　{shot['camera']}\n画面　{shot['action']}{timing}\n声音　{''.join(audio)}"
    )


def title(index, a, b, start, offset):
    return f"【镜{index}｜段内 {seconds(a - start)}–{seconds(b - start)} 秒｜全片 {timecode(a + offset)}–{timecode(b + offset)}】"


def authored_block(raw, headers, i):
    camera = headers[i][8]
    cue = f"构图／运镜　{camera}\n" if camera else ""
    stop = headers[i + 1].start() if i + 1 < len(headers) else None
    return cue + raw[headers[i].end() : stop].strip()


def section(data, first, last, *, planning=False):
    """Select a local span before applying a different provider's timing grid."""
    report = audit(data, replan=True)
    if report["errors"]:
        raise ValueError("、".join(report["errors"]))
    shots = data["shots"]
    original = data.get("first_shot", 1)
    left, right = first - original, last - original + 1
    if not 0 <= left < right <= len(shots):
        raise ValueError(
            f"请按原镜号选择 {original}–{original + len(shots) - 1} 内的连续范围"
        )
    if (
        left
        and shots[left - 1].get("keep_next")
        or right < len(shots)
        and shots[right - 1].get("keep_next")
    ):
        raise ValueError("所选范围拆开了指定连拍镜头，请向两侧扩展")
    a, b = shots[left]["start"], shots[right - 1]["end"]
    initial = dict(data.get("initial", {}))
    for shot in shots[:left]:
        initial.update(shot.get("in", {}))
        initial.update(shot.get("out", {}))
    excerpt = deepcopy(data)
    for key in (
        "hook",
        "emotion",
        "turn",
        "wins",
        "cliffhanger",
        "cliffhanger_beat",
        "deleted",
        "chars",
    ):
        excerpt.pop(key, None)
    selected = excerpt["shots"][left:right]
    ids = {e["id"] for s in selected for e in s.get("beats", []) if "id" in e}
    offset = timeline_offset(data) + a
    excerpt.update(
        scope="excerpt",
        duration=b - a,
        offset=offset,
        shots=selected,
        first_shot=first,
        initial=initial,
    )
    cuts = [x - a for x in data.get("segments", []) if a + EPS < x < b - EPS] + [b - a]
    excerpt["segments"] = cuts
    if not planning:
        # Selecting existing shots does not imply a new generation request.
        excerpt["range"] = [min(y - x for x, y in zip([0] + cuts, cuts)), b - a]
        excerpt.pop("lengths", None)
    raw = data.get("prompt", "")
    headers = list(HEADER.finditer(raw))
    if raw and not headers:
        raise ValueError("自由格式正文不能自动截取镜头")
    blocks = []
    start = 0
    for i, shot in enumerate(selected):
        shot["start"] -= a
        shot["end"] -= a
        for e in shot.get("beats", []):
            if "after" in e:
                # External dependencies were already checked against the full source.
                e["after"] = [x for x in e["after"] if x in ids]
        if headers:
            j = left + i
            content = authored_block(raw, headers, j)
            blocks.append(
                title(first + i, shot["start"], shot["end"], start, offset)
                + "\n"
                + content
            )
        if any(abs(shot["end"] - x) < EPS for x in cuts):
            start = shot["end"]
    if blocks:
        excerpt["prompt"] = "\n\n".join(blocks)
    return excerpt


def render(data, proposal=None, chars=None, profile=None, *, execution=False):
    """Return prompts and review flags. Never modify the caller's original clock."""
    if execution and profile not in (None, "seedance-2.5", "seedance-2.5-flash"):
        raise ValueError(
            "五段执行稿适用于通用中文时间线或 Seedance 2.5。其他入口保留各自格式，请去掉 --execution"
        )
    if execution and data.get("prompt"):
        raise ValueError(
            "已有手写正文，不能静默替换。请先核对并将镜头写入结构化字段，在副本中移除 prompt"
        )
    if profile and proposal is None:
        proposal = options(
            data,
            argparse.Namespace(
                profile=profile, seconds=None, lengths=None, input_video_seconds=None
            ),
        )
    report = audit(data, replan=proposal is not None)
    if report["errors"]:
        raise ValueError("、".join(report["errors"]))
    if not text(data.get("style")):
        raise ValueError("缺少独立的 style，请填写每段共用的空间和声画要求")
    active = asset_list(data)
    raw = data.get("prompt", "")
    headers = list(HEADER.finditer(raw))
    if raw and not headers:
        raise ValueError("自由格式正文不能自动分镜，请使用标准镜头标题或结构化分镜")
    p = dict(data)
    p.pop("prompt", None)
    p.pop("chars", None)
    if proposal:
        p.update(
            {
                k: proposal[k]
                for k in ("range", "segments", "lengths", "max_shots")
                if k in proposal
            }
        )
        checked = audit(p)
        if checked["errors"]:
            raise ValueError("、".join(checked["errors"]))
    cuts = p.get("segments", [p["duration"]])
    offset = timeline_offset(data)
    p["offset"] = offset
    parts = []
    director = []
    errors = []
    lines = []
    start = 0
    first = 1
    states = dict(p.get("initial", {}))
    for i, shot in enumerate(p["shots"], 1):
        states.update(shot.get("in", {}))
        if i == first:
            entry = describe(states)
        states.update(shot.get("out", {}))
        a, b = shot["start"], shot["end"]
        header = title(i + p.get("first_shot", 1) - 1, a, b, start, offset)
        if headers:
            block = authored_block(raw, headers, i - 1)
        else:
            block = body(shot, i)
        if not block:
            raise ValueError(f"镜{i} 缺正文")
        lines.append(header + "\n" + block)
        if abs(b - cuts[len(parts)]) > EPS:
            continue
        if not entry or not states:
            raise ValueError(f"镜{first} 到镜{i} 缺首尾状态")
        prefix = f"本段 {seconds(b - start)} 秒，{len(lines)} 镜。{p['style']}\n起幅　{entry}。"
        suffix = f"结束画面　{describe(states)}。"
        prompt = "\n\n".join([prefix, *lines, suffix])
        director.append(prompt)
        if profile or execution:
            group = p["shots"][first - 1 : i]
            if execution:
                settings(p, profile, b - start)
                prompt = execution_prompt(
                    p, group, entry, describe(states), report["review"]
                )
                visual = False
            else:
                prompt, visual = adapt(p, group, profile, entry)
            if (
                profile
                and profile.startswith("veo-")
                and not text(group[0].get("entry_en"))
            ):
                report["review"].append(f"镜{first} 缺 entry_en，请复查英文稿起幅")
            if visual:
                report["review"].append(
                    "此预设输出画面稿。原对白和同期声另见 --audio，勿把画面稿当作带音轨的成片"
                )
            part_errors = []
            check_prompt(
                {"prompt": prompt, "assets": active, "shots": []},
                part_errors,
                report["review"],
            )
            lost = set(asset_tags(director[-1])) - set(asset_tags(prompt))
            if lost:
                report["review"].append(
                    f"段{len(parts) + 1} 模型稿未点名导演稿素材 "
                    + "、".join(sorted(lost))
                    + "，核对绑定与用途"
                )
            if not part_errors and profile and profile.startswith("wan-3.0"):
                prompt = wan_references(
                    prompt, active if "bindings" in p else None, report["review"]
                )
            profile_checks(profile, active, prompt, part_errors, report["review"])
            errors.extend(f"段{len(parts) + 1} {e}" for e in part_errors)
        if chars and not chars[0] <= len(prompt) <= chars[1]:
            raise ValueError(
                f"段{len(parts) + 1} 正文{len(prompt)}字符，超出要求 {chars}"
            )
        parts.append(prompt)
        lines = []
        first = i + 1
        start = b
    check_prompt(dict(p, prompt="\n\n".join(director)), errors, report["review"])
    if errors:
        raise ValueError("、".join(errors))
    return parts, list(dict.fromkeys(report["review"]))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    arguments(parser)
    parser.add_argument(
        "--shots",
        nargs=2,
        type=int,
        metavar=("FIRST", "LAST"),
        help="先按原镜号截取连续片段，再按入口分段",
    )
    parser.add_argument("--part", type=int, help="只取一段，从 1 起算")
    parser.add_argument(
        "--chars", nargs=2, type=int, metavar=("MIN", "MAX"), help="逐段核对正文字符数"
    )
    output = parser.add_mutually_exclusive_group()
    output.add_argument(
        "--audio", action="store_true", help="只导出原声台词与同期声清单"
    )
    output.add_argument(
        "--execution", action="store_true", help="输出五段执行稿，设置另列"
    )
    output.add_argument(
        "--execution-json",
        action="store_true",
        help="逐段输出 settings 与 prompt 的本地清单",
    )
    args = parser.parse_args()
    try:
        data = read_json(args.path)
        planning = any(
            (args.seconds, args.lengths, args.profile, args.input_video_seconds)
        )
        if args.shots:
            data = section(data, *args.shots, planning=planning)
        if args.audio and (args.chars or planning and args.part is None):
            parser.error("--audio 与排段选项同用时请指定 --part，不能同时指定 --chars")
        proposal = options(data, args) if planning else None
        if args.audio:
            report = audit(data, replan=proposal is not None)
            if report["errors"]:
                raise ValueError("、".join(report["errors"]))
            for message in report["review"]:
                print("待核", message, file=sys.stderr)
            window = None
            if args.part is not None:
                cuts = [0] + (proposal or data).get("segments", [data["duration"]])
                if not 1 <= args.part < len(cuts):
                    raise ValueError(f"--part 须在 1 到 {len(cuts) - 1} 之间")
                window = cuts[args.part - 1 : args.part + 1]
            print(audio_sheet(data, window))
            return
        execution = args.execution or args.execution_json
        parts, notes = render(
            data, proposal, args.chars, args.profile, execution=execution
        )
        if args.profile == "runway-kling3.0-multi":
            notes.append("仅导出各段 providerSettings。提交时另核模型 ID、画幅等参数")
        for message in notes:
            print("待核", message, file=sys.stderr)
        if args.part is not None and not 1 <= args.part <= len(parts):
            raise ValueError(f"--part 须在 1 到 {len(parts)} 之间")
        if execution:
            cuts = [0] + (proposal or data).get("segments", [data["duration"]])
            records = [
                {
                    "part": i,
                    "settings": settings(data, args.profile, cuts[i] - cuts[i - 1]),
                    "prompt": body,
                }
                for i, body in enumerate(parts, 1)
                if args.part is None or args.part == i
            ]
            if args.execution_json:
                print(json.dumps(records, ensure_ascii=False, indent=2))
            else:
                for record in records:
                    print(
                        "单独设置",
                        record["part"],
                        json.dumps(record["settings"], ensure_ascii=False),
                        file=sys.stderr,
                    )
                print("\n\n---\n\n".join(record["prompt"] for record in records))
        elif args.part is not None:
            print(parts[args.part - 1])
        elif args.profile == "runway-kling3.0-multi" and len(parts) > 1:
            print(
                json.dumps(
                    [json.loads(part) for part in parts], ensure_ascii=False, indent=2
                )
            )
        else:
            print("\n\n---\n\n".join(parts))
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


if __name__ == "__main__":
    main()
