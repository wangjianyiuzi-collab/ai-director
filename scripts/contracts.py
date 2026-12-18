"""Small shared input and timing rules. No model or network dependencies."""

import json
import math
import re
import sys
from pathlib import Path

EPS = 1e-6


def read_json(src):
    def no_duplicates(pairs):
        data = {}
        for key, value in pairs:
            if key in data:
                raise ValueError(f"JSON 键重复 {key}")
            data[key] = value
        return data

    def not_finite(token):
        raise ValueError(f"JSON 数值无效 {token}")

    raw = sys.stdin.read() if src == "-" else Path(src).read_text(encoding="utf-8-sig")
    data = json.loads(raw, object_pairs_hook=no_duplicates, parse_constant=not_finite)
    if not isinstance(data, dict):
        raise ValueError("顶层应为 JSON 对象")
    return data


def text(value):
    return isinstance(value, str) and bool(value.strip())


def num(x):
    if type(x) not in (int, float) or x < 0 or not math.isfinite(x):
        raise ValueError(f"时间和范围必须是非负有限数，收到 {x!r}")
    return x


def pair(value, field):
    if not isinstance(value, (tuple, list)) or len(value) != 2:
        raise ValueError(f"{field} 需要两个数")
    lo, hi = map(num, value)
    if lo > hi:
        raise ValueError(f"{field} 下限不能大于上限")
    return lo, hi


def check_types(obj, path, fields):
    if not isinstance(obj, dict):
        raise ValueError(f"{path} 应为对象")
    for kind, keys in fields.items():
        for key in keys.split():
            if key in obj and type(obj[key]) is not kind:
                raise ValueError(f"{path}.{key} 应为 {kind.__name__}")


def strings(value, path):
    if not isinstance(value, list) or not all(text(x) for x in value):
        raise ValueError(f"{path} 应为非空字符串组成的数组")
    return value


def validate(p):
    check_types(
        p,
        "时间线",
        {
            list: "shots segments wins emotion turn deleted lengths",
            str: "scope prompt cliffhanger cliffhanger_beat style style_short style_en style_visual ratio constraints",
            dict: "initial locks hook asset_roles",
        },
    )
    if (
        p.get("scope") not in ("episode", "excerpt")
        or not p.get("shots")
        or not num(p.get("duration"))
    ):
        raise ValueError("检查 scope、duration 和非空的 shots")
    if not num(p.get("cps", 4)):
        raise ValueError("cps 必须大于 0")
    num(p.get("offset", 0))
    asset_list(p)
    if "chars" in p:
        if not all(type(x) is int for x in pair(p["chars"], "chars")):
            raise ValueError("chars 应为两个整数")
    if type(p.get("first_shot", 1)) is not int or p.get("first_shot", 1) < 1:
        raise ValueError("first_shot 必须为正整数")
    if "max_shots" in p and (type(p["max_shots"]) is not int or p["max_shots"] < 1):
        raise ValueError("max_shots 必须为正整数")
    if "range" in p and not pair(p["range"], "range")[0]:
        raise ValueError("range 必须从正数开始")
    if "lengths" in p and (not p["lengths"] or not all(num(x) for x in p["lengths"])):
        raise ValueError("lengths 需要至少一个正数")
    for i, shot in enumerate(p["shots"], 1):
        label = f"镜{i:02d}"
        check_types(
            shot,
            label,
            {
                dict: "in out bridge",
                list: "beats",
                bool: "cut_after keep_next",
                str: "action camera sound short motion visual_en entry_en sound_short exit_short purpose first_frame transition",
            },
        )
        if "start" not in shot or "end" not in shot:
            raise ValueError(label + " 缺 start 或 end")
        if shot.get("cut_after") and shot.get("keep_next"):
            raise ValueError(label + " 的 cut_after 与 keep_next 互斥")
        for j, e in enumerate(shot.get("beats", []), 1):
            path = f"{label} 动作{j}"
            check_types(
                e,
                path,
                {
                    dict: "identity",
                    bool: "measured",
                    str: "what line id speaker reaction",
                },
            )
            if "at" not in e or "seconds" not in e:
                raise ValueError(path + " 缺 at 或 seconds")
            if "hold" in e and (not e.get("line") or not num(e["hold"])):
                raise ValueError(path + " hold 只能为对白指定正数秒的句后留白")
            if "reaction" in e and not e.get("line"):
                raise ValueError(path + " reaction 只能跟在对白后，动作单独填写 what")
            for key in ("id", "line", "speaker", "reaction"):
                if key in e and not text(e[key]):
                    raise ValueError(f"{path}.{key} 不能为空")
            for key in ("after", "uses"):
                vals = strings(e.get(key, []), path + "." + key)
                if len(set(vals)) != len(vals):
                    raise ValueError(f"{path}.{key} 有重复项")
    for key in ("emotion", "turn", "wins", "deleted"):
        if any(not isinstance(item, dict) for item in p.get(key, [])):
            raise ValueError(key + " 每项应为对象")


def allowed(span, lo, hi, lengths):
    return lo - EPS <= span <= hi + EPS and (
        not lengths or any(abs(span - x) <= EPS for x in lengths)
    )


def limits(p):
    lengths = p.get("lengths")
    if "range" in p:
        return pair(p["range"], "range")
    if lengths:
        return min(lengths), max(lengths)
    return 20, 30


def seconds(t):
    return f"{t:.6f}".rstrip("0").rstrip(".")


def timecode(t):
    minutes, sec = divmod(round(t, 6), 60)
    return f"{int(minutes):02d}:{sec:09.6f}".rstrip("0").rstrip(".")


def timeline_offset(data):
    """Legacy excerpts may declare their origin once in the task preamble."""
    raw = data.get("prompt", "")
    if data.get("scope") != "excerpt" or "｜本段" not in raw:
        return data.get("offset", 0)
    m = re.search(
        r"全片\s*(\d+):(\d+(?:\.\d+)?)\s*至\s*(\d+):(\d+(?:\.\d+)?)",
        raw.partition("【镜")[0],
    )
    if not m:
        return data.get("offset", 0)
    start = int(m[1]) * 60 + float(m[2])
    end = int(m[3]) * 60 + float(m[4])
    if (
        float(m[2]) >= 60
        or float(m[4]) >= 60
        or abs(data.get("offset", start) - start) > EPS
        or abs(end - start - data["duration"]) > EPS
    ):
        raise ValueError("旧稿开头的全片时间与 offset 或 duration 不符")
    return start


def asset_tags(value):
    # Preserve the two different naming systems, including multi-digit indices.
    for found in re.finditer(
        r"@(图片|音频|视频)\s*([0-9]+)|\{\{\s*Mixed\s+([0-9]+)\s*\}\}", value
    ):
        medium, index, mixed = found.groups()
        yield "{{Mixed " + mixed + "}}" if mixed else "@" + medium + index


def asset_list(p):
    """Return active project IDs in upload order, without renumbering."""

    def labels(field):
        result = []
        for raw in strings(p.get(field, []), field):
            tags = list(asset_tags(raw))
            if (
                len(tags) != 1
                or "".join(raw.split()) != "".join(tags[0].split())
                or not re.search(r"(?<![0-9])[1-9][0-9]*", tags[0])
            ):
                raise ValueError(f"{field} 每项仅填一个从 1 开始的素材编号")
            result.append(tags[0])
        if len(set(result)) != len(result):
            raise ValueError(f"{field} 含重复编号")
        return result

    library = labels("assets")
    if "bindings" not in p:
        return library
    selected = labels("bindings")
    missing = set(selected) - set(library)
    if missing:
        raise ValueError("bindings 未在 assets 登记 " + "、".join(sorted(missing)))
    return selected
