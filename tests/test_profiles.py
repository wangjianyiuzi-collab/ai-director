"""Regression cases for the prompt and model boundaries in references/models.md."""

import argparse
import copy
import json
import re
import subprocess
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from scripts.audit import audit  # noqa: E402
from scripts.export import render, section  # noqa: E402
from scripts.plan import options  # noqa: E402
from scripts.profiles import PROFILES, apply_options, profile_checks  # noqa: E402
from scripts.writing import audio_sheet  # noqa: E402


def configuration(name, refs=None, seconds=None, lengths=None):
    return argparse.Namespace(
        profile=name, input_video_seconds=refs, seconds=seconds, lengths=lengths
    )


def source(path):
    return json.loads((ROOT / path).read_text(encoding="utf8"))


def split(data, name, **kw):
    return options(data, configuration(name, **kw))


def cues(data):
    return [b["line"] for s in data["shots"] for b in s["beats"] if "line" in b]


def timeline(spans):
    t = 0
    shots = []
    for span in spans:
        shots.append({"start": t, "end": t + span})
        t += span
    return dict(scope="excerpt", duration=t, shots=shots)


class ModelTests(unittest.TestCase):
    def setUp(self):
        self.p = source("references/example.json")
        self.ep = source("examples/repair.json")

    def test_documented_modes_against_both_stories(self):
        # Expected numbers of calls, keeping each original shot intact.
        expected = {
            "seedance-2.0": (2, 8),
            "seedance-2.5": (1, 4),
            "seedance-2.5-flash": (1, 4),
            "wan-2.7-t2v": (2, 8),
            "wan-3.0": (1, 4),
            "wan-3.0-ref-video": (2, 6),
            "veo-3.1": (3, None),
            "veo-3.1-ref": (3, None),
            "omni-1.2": (2, 8),
            "omni-1.2-frames": (3, 13),
            "gen4.5-t2v": (3, 13),
            "gen4.5-i2v": (3, 13),
            "runway-kling3.0-multi": (2, None),
            "runway-kling4.0-t2v": (1, 4),
            "runway-kling4.0-flash-t2v": (2, 6),
            "hailuo-2.3-768p": (None, None),
            "hailuo-2.3-1080p": (None, None),
            "viduq3-turbo-i2v": (2, 7),
            "viduq3-turbo-ref": (2, 7),
            "ltx-2.5-fast-1080p24": (2, 6),
            "ltx-2.5-pro-1080p24": (3, None),
        }
        doc = (ROOT / "references/models.md").read_text(encoding="utf8")
        self.assertEqual(set(PROFILES), set(expected))
        for name, pair in expected.items():
            self.assertIn("`" + name + "`", doc)
            for data, calls in zip((self.p, self.ep), pair):
                with self.subTest(name=name, duration=data["duration"]):
                    args = configuration(
                        name, [6, 4] if name == "wan-3.0-ref-video" else None
                    )
                    if calls is None:
                        with self.assertRaisesRegex(ValueError, "整数|镜尾组合"):
                            options(data, args)
                        continue
                    before = copy.deepcopy(data)
                    result = options(data, args)
                    self.assertEqual(result["calls"], calls)
                    self.assertEqual(sum(result["durations"]), data["duration"])
                    self.assertTrue(
                        set(result["durations"]) <= set(PROFILES[name].seconds)
                    )
                    outputs, notes = render(data, result, profile=name)
                    self.assertEqual(len(outputs), calls)
                    script = "\n".join(outputs)
                    if "画面稿" in str(notes):
                        self.assertFalse(any(line in script for line in cues(data)))
                        script = audio_sheet(data)
                    if name.startswith("omni-"):
                        self.assertNotRegex(script, r'[“”"]')
                        self.assertEqual(
                            re.findall("说: ([^\\s]+)", script), cues(data)
                        )
                    else:
                        self.assertEqual(re.findall("“([^”]+)”", script), cues(data))
                    self.assertEqual(before, data)

    def test_discrete_hailuo_resolution(self):
        # A different edit can make the original 24 s work at 6 s per call.
        recut = timeline([4, 2, 2, 4, 4, 2, 2, 4])
        for suffix in ["768p", "1080p"]:
            self.assertEqual(split(recut, "hailuo-2.3-" + suffix)["durations"], [6] * 4)
        self.assertEqual(split(timeline([5, 5]), "hailuo-2.3-768p")["durations"], [10])
        with self.assertRaisesRegex(ValueError, "镜尾组合"):
            split(timeline([5, 5]), "hailuo-2.3-1080p")

    def test_tighter_local_limit_cannot_widen_a_model(self):
        self.assertEqual(
            split(self.p, "seedance-2.5", seconds=[6, 10])["durations"], [8] * 3
        )
        self.assertEqual(
            split(self.p, "veo-3.1", seconds=[1, 30])["durations"], [8] * 3
        )
        for values in ([7, 11], [False, 8], [], [-1, 8]):
            with self.assertRaises(ValueError):
                split(self.p, "veo-3.1", lengths=values)
        with self.assertRaises(ValueError):
            split(dict(self.p, lengths=[True, 8]), "veo-3.1")

    def test_ignored_or_unknown_video_duration_is_not_zero(self):
        name = "wan-3.0-ref-video"
        for refs in (None, [], [16], [14, 2], [0], [1] * 6, [float("nan")]):
            with self.assertRaises(ValueError):
                split(self.p, name, refs=refs)
        self.assertEqual(split(self.p, name, refs=[6])["durations"], [24])
        self.assertEqual(split(self.p, name, refs=[6.01])["durations"], [12, 12])
        self.p.update(assets=["@视频1", "@视频2"])
        with self.assertRaisesRegex(ValueError, "编号数量"):
            split(self.p, name, refs=[5])
        with self.assertRaisesRegex(ValueError, "包含视频"):
            split(self.p, "wan-3.0")
        with self.assertRaisesRegex(ValueError, "仅用于"):
            split(self.p, "veo-3.1", refs=[5])

    def test_separate_library_and_bound_media(self):
        self.p.update(assets=[f"@图片{i}" for i in range(1, 22)])
        split(self.p, "seedance-2.5")
        for name in ("seedance-2.0", "seedance-2.5-flash"):
            with self.assertRaisesRegex(ValueError, "单次参考上限"):
                split(self.p, name)
        self.p["bindings"] = ["@图片1", "@图片21"]
        self.p["style_short"] += "@图片21 只取店内布局。"
        r = split(self.p, "seedance-2.0")
        self.assertIn("@图片21", render(self.p, r, profile=r["profile"])[0][0])
        self.p["bindings"] = ["@图片1"]
        with self.assertRaisesRegex(ValueError, "缺引用 @图片21"):
            render(self.p, r, profile=r["profile"])
        self.p["bindings"] = ["@图片22"]
        with self.assertRaisesRegex(ValueError, "未在 assets"):
            audit(self.p)

    def test_wan_numbering_needs_explicit_media_order(self):
        k = "wan-3.0-ref-video"
        self.p.update(assets=["@图片1", "@图片21", "@视频5", "@音频4"])
        self.p["style_short"] += (
            "@图片21 取衣服，@图片1 取背景，@视频5 取动作，@音频4 取音色。"
        )
        with self.assertRaisesRegex(ValueError, "上传顺序"):
            render(self.p, split(self.p, k, refs=[6]), profile=k)
        self.p["bindings"] = ["@图片21", "@视频5", "@图片1", "@音频4"]
        before = copy.deepcopy(self.p)
        out, notes = render(self.p, split(self.p, k, refs=[6]), profile=k)
        self.assertIn("图1 取衣服，图2 取背景，视频1 取动作，音频1 取音色", out[0])
        self.assertIn("@图片21 → 图1", str(notes))
        self.assertEqual(self.p, before)

    def test_silent_loss_of_reference_in_model_copy_is_flagged(self):
        self.p["assets"] = ["@图片3"]
        self.p["style"] += "参考 @图片3 的灯光。"
        _, notes = render(self.p, profile="seedance-2.5")
        self.assertIn("未点名导演稿素材 @图片3", str(notes))

    def test_asset_key_validation(self):
        for inventory in (["@图片1", "@图片 1"], ["@图片0"], ["图2"], ["{{Mixed 01}}"]):
            with self.assertRaisesRegex(ValueError, "assets"):
                audit(dict(self.p, assets=inventory))
        with self.assertRaisesRegex(ValueError, "音频参考"):
            split(dict(self.p, assets=["@音频1"]), "seedance-2.0")
        split(dict(self.p, assets=["@音频1"]), "seedance-2.5")
        self.assertIn(
            "Mixed",
            str(split(dict(self.p, assets=["{{Mixed 2}}"]), "seedance-2.0")["review"]),
        )

    def test_soft_note_and_hard_limit_are_distinct(self):
        errors, notes = [], []
        profile_checks("seedance-2.5", [], "镜" * 501, errors, notes)
        self.assertEqual(errors, [])
        self.assertIn("500", str(notes))
        profile_checks("gen4.5-t2v", [], "\U0001f3ac" * 500, errors, notes)
        self.assertEqual(errors, [])
        profile_checks("gen4.5-t2v", [], "\U0001f3ac" * 501, errors, notes)
        self.assertIn("1002 UTF-16", str(errors))

    def test_multiprompt_caps_and_integer_shots(self):
        k = "runway-kling3.0-multi"
        r = split(self.p, k)
        out, _ = render(self.p, r, profile=k)
        self.assertEqual(len(out), 2)
        for part in out:
            settings = json.loads(part)["providerSettings"]
            self.assertEqual(settings["shotType"], "customize")
            self.assertEqual([s["duration"] for s in settings["multiPrompt"]], [4] * 3)
        with self.assertRaisesRegex(ValueError, "3.5"):
            split(self.ep, k)
        self.assertEqual(split(timeline([2] * 7), k)["calls"], 2)
        configured = apply_options(
            dict(timeline([2] * 7), segments=[14]), configuration(k)
        )
        self.assertIn("最多 6 镜", str(audit(configured)["errors"]))
        self.p["shots"][1]["short"] = "字" * 512
        with self.assertRaisesRegex(ValueError, "512"):
            render(self.p, r, profile=k)

    def test_all_declared_anchors_in_time(self):
        result = audit(self.ep)
        self.assertEqual(result["errors"], [])
        self.assertEqual(result["review"], [])
        self.assertEqual(
            result["dialogue"], {"measured": 0, "estimated": len(cues(self.ep))}
        )
        for k, edit in [
            ("错镜", lambda d: d["turn"][0].update(beat="s1b2")),
            ("缺代价", lambda d: d["wins"][0].update(cost_beat="no-shot")),
            ("悬念提前", lambda d: d.update(cliffhanger_beat="s22b1")),
            (
                "再次拨号过早",
                lambda d: d["shots"][17]["beats"][0].update(after=["s18b4"]),
            ),
        ]:
            with self.subTest(k=k):
                data = copy.deepcopy(self.ep)
                edit(data)
                self.assertTrue(audit(data)["errors"])

    def test_held_looks_and_audio_use_different_clocks(self):
        k = "seedance-2.0"
        parts, _ = render(self.ep, split(self.ep, k), profile=k)
        self.assertEqual(len(parts), 8)
        self.assertIn("橙机屏幕朝下", parts[5])
        for line in ("你再拨一次。", "她手机坏了。"):
            self.assertEqual(parts[5].count(line), 1)
        self.assertLess(parts[5].index("她手机坏了。"), parts[5].index("收起笑"))
        self.assertIn("01:09–01:10.7", audio_sheet(self.ep))
        self.assertIn("00:33–00:35", audio_sheet(self.p))
        self.assertIn("估时", audio_sheet(self.p))
        self.p["shots"][-1]["beats"][1]["measured"] = True
        self.assertIn("实测", audio_sheet(self.p))

    def test_retiming_never_changes_programme_time(self):
        result = split(self.p, None, seconds=[8, 10])
        director, notes = render(self.p, result)
        self.assertIn("【镜3｜段内 0–4 秒｜全片 00:20–00:24】", director[1])
        self.assertIn("右袖被捏住", director[2])
        self.assertEqual("".join(director).count("谁说我答应借了？"), 1)
        self.assertNotIn("分段已变化", str(notes))
        self.assertIn("局部片段", str(notes))
        with self.assertRaisesRegex(ValueError, "字符"):
            render(self.p, result, [1, 90])

    def test_reference_outputs_have_no_implicit_translation(self):
        self.p["shots"][2].pop("visual_en")
        with self.assertRaisesRegex(ValueError, "visual_en"):
            render(self.p, split(self.p, "veo-3.1"), profile="veo-3.1")
        self.ep["shots"][0]["beats"][1].pop("speaker")
        with self.assertRaisesRegex(ValueError, "speaker"):
            render(self.ep)

    def test_one_body_per_copyable_block(self):
        k = "seedance-2.5"
        parts, notes = render(self.ep, split(self.ep, k), profile=k)
        self.assertFalse(notes)
        doc = (ROOT / "examples/repair.md").read_text(encoding="utf8")
        self.assertEqual(re.findall(r"```text\n([\s\S]*?)\n```", doc), parts)
        self.assertTrue(all(len(p) <= 500 for p in parts))
        for group in parts:
            self.assertIn("镜头1 [0–", group)
            self.assertIn("–24秒]", group)

    def test_isolated_provider_switch_keeps_original_clock(self):
        before = copy.deepcopy(self.ep)
        piece = section(self.ep, 16, 18, planning=True)
        self.assertEqual(piece["offset"], 61)
        self.assertEqual(piece["first_shot"], 16)
        k = "runway-kling3.0-multi"
        calls = split(piece, k)
        out, _ = render(piece, calls, profile=k)
        prompts = json.loads(out[0])["providerSettings"]["multiPrompt"]
        self.assertEqual([x["duration"] for x in prompts], [3, 3, 5])
        self.assertIn("橙机屏幕朝下", prompts[0]["prompt"])
        self.assertIn("橙机朝上熄屏", prompts[-1]["prompt"])
        self.assertIn("镜18 01:09–01:10.7", audio_sheet(piece))
        self.assertEqual(self.ep, before)
        with self.assertRaisesRegex(ValueError, "整数"):
            split(self.ep, k)

    def test_slice_cannot_break_handoff_or_hide_bad_dependency(self):
        for first, last in [(0, 2), (5, 4), (4, 25), (18, 18), (15, 17)]:
            with self.subTest(first=first, last=last), self.assertRaises(ValueError):
                section(self.ep, first, last)
        self.ep["shots"][15]["beats"][0]["after"] = ["s22b1"]
        with self.assertRaisesRegex(ValueError, "开始早于"):
            section(self.ep, 16, 18)

    def test_slice_preserves_source_text_and_segment_resets(self):
        p = section(self.p, 4, 6)
        body = render(p)[0][0]
        self.assertIn("【镜4｜段内 0–4 秒｜全片 00:24–00:28】", body)
        self.assertEqual(re.findall("“([^”]+)”", body), cues(self.p)[-2:])
        p = section(self.ep, 11, 15)
        parts, _ = render(p)
        self.assertEqual(len(parts), 2)
        self.assertIn("【镜13｜段内 0–4 秒｜全片 00:48–00:52】", parts[1])

    def test_audio_by_part_matches_independent_shot_excerpt(self):
        cp = subprocess.run(
            [
                sys.executable,
                "-B",
                str(ROOT / "scripts/export.py"),
                str(ROOT / "examples/repair.json"),
                "--audio",
                "--part",
                "6",
                "--profile",
                "seedance-2.0",
            ],
            capture_output=True,
            text=True,
        )
        self.assertEqual(cp.returncode, 0, cp.stderr)
        self.assertEqual(cp.stdout.strip(), audio_sheet(section(self.ep, 16, 18)))

    def test_clean_cli_output_and_exit_status(self):
        examples = [
            (
                "export",
                ["--profile", "seedance-2.0", "--part", "2"],
                0,
                "谁说我答应借了？",
            ),
            ("export", ["--audio"], 0, "00:33"),
            ("export", ["--audio", "--profile", "veo-3.1"], 2, ""),
            ("export", ["--part", "0"], 2, ""),
            ("audit", ["--profile", "veo-3.1-ref"], 1, "生成时长"),
            ("export", ["--profile", "hailuo-2.3-1080p"], 2, ""),
        ]
        for command, flags, exit_, part in examples:
            with self.subTest(flags=flags):
                cp = subprocess.run(
                    [
                        sys.executable,
                        "-B",
                        str(ROOT / ("scripts/" + command + ".py")),
                        "-",
                        *flags,
                    ],
                    input=json.dumps(self.p),
                    capture_output=True,
                    text=True,
                )
                self.assertEqual(cp.returncode, exit_, cp.stderr)
                self.assertIn(part, cp.stdout)
                if command == "export":
                    self.assertNotIn("待核", cp.stdout)
                self.assertNotIn("Traceback", cp.stderr)
                if exit_ == 2:
                    self.assertEqual(cp.stdout, "")


if __name__ == "__main__":
    unittest.main()
