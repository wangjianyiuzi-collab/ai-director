"""Offline planning presets. IDs are local labels, not provider request bodies."""

from copy import copy
from dataclasses import dataclass
from typing import Optional, Tuple

if __package__:
    from .contracts import EPS, asset_list, num, pair, validate
else:
    from contracts import EPS, asset_list, num, pair, validate


@dataclass(frozen=True)
class Profile:
    seconds: Tuple[int, ...]
    writing: str
    limit: Optional[int] = None
    # Simultaneously submitted images, videos and audio clips (when known).
    assets: Optional[Tuple[int, int, int]] = None
    utf16: bool = False
    max_shots: Optional[int] = None


def through(a, b):
    return tuple(range(a, b + 1))


# Scope, exceptions and primary links are maintained together in references/models.md.
PROFILES = {
    "seedance-2.0": Profile(through(4, 15), "order", assets=(9, 3, 3)),
    "seedance-2.5": Profile(through(4, 30), "timed", assets=(30, 10, 10)),
    "seedance-2.5-flash": Profile(through(4, 30), "timed", assets=(10, 5, 5)),
    "wan-2.7-t2v": Profile(through(2, 15), "timed", 5000),
    "wan-3.0": Profile(through(2, 30), "timed", 20000, assets=(10, 5, 5)),
    "wan-3.0-ref-video": Profile(through(2, 30), "timed", 20000, assets=(10, 5, 5)),
    "veo-3.1": Profile((4, 6, 8), "english"),
    "veo-3.1-ref": Profile((8,), "english"),
    "omni-1.2": Profile(through(3, 15), "order"),
    "omni-1.2-frames": Profile(through(3, 10), "order"),
    "gen4.5-t2v": Profile(through(2, 10), "prose", 1000, utf16=True),
    "gen4.5-i2v": Profile(through(2, 10), "motion", 1000, utf16=True),
    "runway-kling3.0-multi": Profile(through(3, 15), "multiprompt", max_shots=6),
    "runway-kling4.0-t2v": Profile(through(3, 30), "timed"),
    "runway-kling4.0-flash-t2v": Profile(through(3, 20), "timed"),
    "hailuo-2.3-768p": Profile((6, 10), "motion", 2000),
    "hailuo-2.3-1080p": Profile((6,), "motion", 2000),
    "viduq3-turbo-i2v": Profile(through(1, 16), "motion", 20000),
    "viduq3-turbo-ref": Profile(through(3, 16), "order", 5000),
    "ltx-2.5-fast-1080p24": Profile(through(6, 20)[::2], "prose"),
    "ltx-2.5-pro-1080p24": Profile((6, 8, 10), "prose"),
}


def add_profile_arguments(parser):
    parser.add_argument(
        "--profile",
        choices=sorted(PROFILES),
        help="按 references/models.md 选择具体入口",
    )
    parser.add_argument(
        "--input-video-seconds",
        nargs="+",
        type=float,
        help="万相 3.0 参考视频各段时长，单位秒",
    )


def apply_options(p, opts):
    """Keep explicit limits and supported lengths together, without editing the input."""
    validate(p)
    data = copy(p)
    name = opts.profile
    refs = opts.input_video_seconds
    manual = opts.lengths
    bounds = opts.seconds
    if refs and name != "wan-3.0-ref-video":
        raise ValueError("--input-video-seconds 仅用于 wan-3.0-ref-video")
    if manual is not None and (not manual or not all(num(x) for x in manual)):
        raise ValueError("--lengths 需为正数")
    if bounds and pair(bounds, "--seconds")[0] == 0:
        raise ValueError("--seconds 下限须大于零")
    if name:
        profile = PROFILES[name]
        choices = profile.seconds
        if profile.max_shots:
            data["max_shots"] = min(
                data.get("max_shots", profile.max_shots), profile.max_shots
            )
        if profile.writing == "multiprompt":
            for i, shot in enumerate(data["shots"], 1):
                span = num(shot["end"]) - num(shot["start"])
                if abs(span - round(span)) > EPS:
                    raise ValueError(
                        f"镜{i} 为 {span:g} 秒。此入口每镜 duration 要求整数，不自动取整"
                    )
        chosen = asset_list(data)
        videos = sum(t.startswith("@视频") for t in chosen)
        if name == "wan-3.0-ref-video":
            if (
                not refs
                or len(refs) > 5
                or any(not 1 <= num(x) <= 15 for x in refs)
                or sum(refs) > 15 + EPS
            ):
                raise ValueError(
                    "使用 --input-video-seconds 列出实际参考视频时长，共 1–5 段，单段 1–15 秒，合计最多 15 秒"
                )
            if ("bindings" in data or videos) and videos != len(refs):
                raise ValueError("参考视频编号数量与 --input-video-seconds 不一致")
            choices = tuple(x for x in choices if x + sum(refs) <= 30 + EPS)
        if name == "wan-3.0" and videos:
            raise ValueError("包含视频时请使用 wan-3.0-ref-video 并填写实际输入时长")
        lo, hi = pair(
            bounds or data.get("range", [min(choices), max(choices)]), "range"
        )
        subset = manual if manual is not None else data.get("lengths")
        lengths = [
            x for x in choices if lo <= x <= hi and (subset is None or x in subset)
        ]
        if not lengths:
            raise ValueError(f"{name} 与给定范围或可选时长没有交集。请核对任务入口")
        data["lengths"] = lengths
        data["range"] = [min(lengths), max(lengths)]
    else:
        if manual:
            data["lengths"] = manual
            data.pop("range", None)
        if bounds:
            data["range"] = bounds
    return data


def profile_checks(name, assets, prompt, errors, notes):
    """Check a single submitted request, not a library of project-wide assets."""
    if not name:
        return
    profile = PROFILES[name]
    if profile.assets:
        tags = set(assets)
        if any(not t.startswith("@") for t in tags):
            notes.append("Mixed 编号未标明类型，需按本次实际上传清单检查")
        counts = [
            sum(t.startswith("@" + k) for t in tags) for k in ("图片", "视频", "音频")
        ]
        for k, n, cap in zip(("图片", "视频", "音频"), counts, profile.assets):
            if n > cap:
                errors.append(f"{name} {k} {n} 超出单次参考上限 {cap}")
        if (
            name == "seedance-2.0"
            and counts[2]
            and not (counts[0] or counts[1])
            and len(tags) == sum(counts)
        ):
            errors.append("Seedance 2.0 音频参考需要同时提供图片或视频")
    if name.startswith("runway-kling") and assets:
        notes.append("可灵预设只核对 Runway 文生入口的时长或分镜结构，素材组合需另核")
    if not prompt:
        return
    size = len(prompt.encode("utf-16-le")) // 2 if profile.utf16 else len(prompt)
    unit = "UTF-16 码元" if profile.utf16 else "字符"
    if profile.limit and size > profile.limit:
        errors.append(f"{name} 正文 {size} {unit}，超过 {profile.limit}")
    if (
        name.startswith("seedance-")
        and size > 500
        and any("\u4e00" <= c <= "\u9fff" for c in prompt)
    ):
        notes.append("中文正文超过 500 字符，按方舟建议复核信息密度。此项非硬上限")
