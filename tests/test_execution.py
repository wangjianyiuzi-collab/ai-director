"""Exercise the 15-second case, editing controls and independent take notes."""

import copy
import json
import subprocess
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from scripts.audit import audit  # noqa: E402
from scripts.compare import compare  # noqa: E402
from scripts.export import render, section  # noqa: E402


def read(name):
    return json.loads(
        (ROOT / "examples" / (name + ".json")).read_text(encoding="utf-8")
    )


def script(*args):
    return subprocess.run(
        [sys.executable, "-B", str(ROOT / "scripts" / "export.py"), *args],
        text=True,
        capture_output=True,
        cwd=ROOT.parent,
    )


def words(p):
    return [
        (e["speaker"], e["line"]) for s in p["shots"] for e in s["beats"] if "line" in e
    ]


class ExecutionTests(unittest.TestCase):
    def setUp(self):
        self.p = read("repair-15")

    def test_revision_preserves_content_and_cuts(self):
        old = read("repair-15-v1")
        self.assertEqual(words(old), words(self.p))
        self.assertEqual(
            [s["end"] for s in old["shots"]], [s["end"] for s in self.p["shots"]]
        )
        self.assertEqual(self.p["locks"], old["locks"])
        self.assertEqual(audit(self.p)["review"], ["局部片段，整集规则待核"])
        self.assertTrue(any("对白偏紧" in x for x in audit(old)["review"]))

    def test_dialogue_and_sidecar(self):
        before = copy.deepcopy(self.p)
        director = render(self.p)[0][0]
        out = render(self.p, profile="seedance-2.5", execution=True)[0][0]
        self.assertEqual(self.p, before)
        self.assertEqual(out.count("## "), 5)
        self.assertIn(self.p["shots"][1]["purpose"], director)
        self.assertNotIn(self.p["shots"][1]["purpose"], out)
        self.assertNotIn("16:9", out)
        self.assertIn("4.3–5.5 秒", out)
        self.assertIn("说完留 1.5 秒", out)
        self.assertIn("13.5–13.7 秒", out)
        self.assertNotIn("@图片", out)
        last = -1
        for speaker, line in words(self.p):
            self.assertEqual(out.count(line), 1)
            i = out.index("{" + line + "}")
            self.assertGreater(i, last)
            self.assertIn(speaker, out[:i].splitlines()[-1])
            last = i

    def test_cli_keeps_parameters_out_of_prompt(self):
        file = str(ROOT / "examples" / "repair-15.json")
        settings = {"seconds": 15, "profile": "seedance-2.5", "ratio": "16:9"}
        out = script(file, "--profile", "seedance-2.5", "--execution")
        self.assertEqual(out.returncode, 0, out.stderr)
        self.assertIn("16:9", out.stderr)
        data = script(file, "--profile", "seedance-2.5", "--execution-json")
        self.assertEqual(data.returncode, 0, data.stderr)
        self.assertEqual(
            json.loads(data.stdout),
            [{"part": 1, "settings": settings, "prompt": out.stdout.strip()}],
        )
        invalid = script(file, "--audio", "--execution")
        self.assertNotEqual(invalid.returncode, 0)
        self.assertFalse(invalid.stdout)

    def test_segment_clock_state_and_typed_assets(self):
        p = dict(
            self.p,
            range=[7, 8],
            segments=[7, 15],
            assets=["@图片11", "@图片2"],
            bindings=["@图片11"],
            asset_roles={"@图片11": "只取师傅衣着"},
        )
        parts = render(p, execution=True)[0]
        self.assertEqual(len(parts), 2)
        self.assertIn("镜1　0–3 秒", parts[1])
        self.assertIn("0.1–1 秒", parts[1])
        self.assertIn("师傅望着唐姐等回答", parts[1])
        self.assertNotIn("硬切双人侧面", parts[1])
        self.assertNotIn("切黑", parts[0])
        self.assertNotIn("@图片2", parts[0])
        self.assertIn("@图片11 只取师傅衣着", parts[1])
        with self.assertRaisesRegex(ValueError, "asset_roles"):
            render(dict(p, asset_roles={}), execution=True)

    def test_whole_and_selected_spans(self):
        source = read("repair")
        parts = render(source, profile="seedance-2.5", execution=True)[0]
        self.assertEqual(len(parts), 4)
        self.assertEqual(sum(x.count("镜1　0–") for x in parts), 4)
        self.assertEqual("".join(parts).count("{"), 19)
        clip = section(source, 16, 18, planning=True)
        selected = render(clip, profile="seedance-2.5", execution=True)[0][0]
        self.assertIn("本段 11 秒", selected)
        self.assertIn("8–9.7 秒", selected)
        self.assertEqual(selected.count("{"), 3)
        self.assertNotIn("辞职信", selected)

    def test_reject_conflicting_input(self):
        with self.assertRaisesRegex(ValueError, "其他入口"):
            render(self.p, profile="veo-3.1", execution=True)
        with self.assertRaisesRegex(ValueError, "手写正文"):
            render(dict(self.p, prompt="这是已锁定的手写稿"), execution=True)
        with self.assertRaisesRegex(ValueError, "重复"):
            render(dict(self.p, constraints="再说{坏到几点？}"), execution=True)
        with self.assertRaisesRegex(ValueError, "ratio"):
            render(dict(self.p, ratio="16x9"), execution=True)
        with self.assertRaisesRegex(ValueError, "字符"):
            render(self.p, chars=(2, 50), execution=True)

    def test_protect_hold_from_cut_and_interruption(self):
        shot = self.p["shots"][1]
        beat = shot["beats"][1]
        beat["hold"] = 1.51
        self.assertIn("句后留白超出", str(audit(self.p)["errors"]))
        beat["hold"] = 1.5
        shot["beats"].append(
            dict(at=2.4, seconds=0.6, speaker="唐姐", what="插话", line="好。")
        )
        self.assertIn("抢占", str(audit(self.p)["errors"]))
        shot["beats"][-1].pop("line")
        self.assertEqual(audit(self.p)["errors"], [])

    def test_trigger_must_be_finished(self):
        self.p["shots"][3]["beats"][2]["at"] = 3.4
        with self.assertRaisesRegex(ValueError, "早于 why"):
            render(self.p, execution=True)

    def test_invalid_hold(self):
        first = self.p["shots"][0]["beats"]
        for value in [False, 0, "0", -1]:
            first[1]["hold"] = value
            with self.assertRaises(ValueError):
                audit(self.p)
        del first[1]["hold"]
        first[0]["hold"] = 1
        with self.assertRaises(ValueError):
            audit(self.p)

    def test_unscheduled_speech_and_mixed_tags(self):
        self.p.update(assets=["{{Mixed 3}}"], asset_roles={"{{Mixed 3}}": "只取服装"})
        out = render(self.p, execution=True)[0][0]
        self.assertIn("{{Mixed 3}} 只取服装", out)
        for rogue in ("师傅说{不用了。}", "{{额外对白}}", "{甲{乙}}", "字幕{漏一边"):
            with (
                self.subTest(rogue=rogue),
                self.assertRaisesRegex(ValueError, "对白标记"),
            ):
                render(dict(self.p, constraints=rogue), execution=True)

    def test_no_purpose_still_prints_actions_and_hold(self):
        del self.p["shots"][0]["purpose"]
        self.assertIn("0–0.6 秒", render(self.p)[0][0])
        out = render(self.p, profile="seedance-2.5")[0][0]
        self.assertIn("留 1.5 秒", out)

    def test_legacy_header_keeps_both_clocks_and_camera(self):
        shot = self.p["shots"][0]
        p = dict(
            scope="excerpt",
            duration=3.5,
            shots=[shot],
            style=self.p["style"],
            locks=self.p["locks"],
            prompt="全片00:30至00:33.5\n【镜01｜本段00–03.5秒／全片00:30–00:33.5｜近景，横移】\n师傅，能把我手机修坏吗？",
        )
        self.assertFalse(audit(p)["errors"])
        output = render(p)[0][0]
        self.assertIn("近景，横移", output)
        self.assertIn("00:30–00:33.5", output)
        excerpt = section(p, 1, 1)
        self.assertEqual(excerpt["offset"], 30)
        self.assertIn("近景，横移", excerpt["prompt"])
        self.assertIn(
            "时间码",
            str(
                audit(dict(p, prompt=p["prompt"].replace("00:30–", "00:29–")))["errors"]
            ),
        )
        with self.assertRaisesRegex(ValueError, "offset"):
            audit(dict(p, offset=31))

    def test_documented_copy_matches_export(self):
        example = (
            (ROOT / "examples" / "repair-15.md")
            .read_text(encoding="utf-8")
            .split("```text\n", 1)[1]
            .split("\n```", 1)[0]
        )
        self.assertEqual(
            example, render(self.p, profile="seedance-2.5", execution=True)[0][0]
        )

    def test_short_form_keeps_words_and_reaction_order(self):
        prompt = render(self.p, chars=(1, 500), profile="seedance-2.5")[0][0]
        offsets = [prompt.index(line) for _, line in words(self.p)]
        self.assertEqual(offsets, sorted(offsets))
        self.assertLess(prompt.index("留 1.5 秒"), prompt.index("肩膀僵住"))
        self.assertEqual(prompt.count("1.5 秒"), 1)

    def test_silent_script_has_no_implicit_guest_line(self):
        silent = copy.deepcopy(self.p)
        for shot in silent["shots"]:
            for beat in shot["beats"]:
                if beat.pop("line", None):
                    beat.pop("reaction", None)
                    beat.pop("hold", None)
        silent["shots"][-1]["action"] += "客人说{不用了。}"
        with self.assertRaisesRegex(ValueError, "对白标记"):
            render(silent, execution=True)


class TakeTests(unittest.TestCase):
    def setUp(self):
        self.plan = read("repair-15-v1")
        self.take = read("repair-15-observed")

    def test_real_take_separates_cuts_and_replies(self):
        r = compare(self.plan, self.take)
        self.assertEqual(len(r["cuts"]), 4)
        self.assertEqual(r["cuts"][-1]["actual_length"], 5.0)
        self.assertAlmostEqual(r["black_tail"], 8 / 24, places=4)
        self.assertLess(max(abs(x["delta"]) for x in r["cuts"]), 0.3)
        when = next(e for e in r["events"] if e["id"] == "when")
        self.assertEqual(when["delta"], 1.6)
        self.assertEqual(when["actual_to_next"], 0.8)
        self.assertAlmostEqual(when["actual_to_cut"], 0.3083)
        self.assertIn("预留 1.1", str(r["flags"]))
        self.assertIn("still", r["unverified"])

    def test_unmeasured_is_unknown(self):
        del self.take["events"]["time"]
        self.take["events"]["when"].pop("speaker")
        r = compare(self.plan, self.take)
        when = next(e for e in r["events"] if e["id"] == "when")
        self.assertIsNone(when["actual_to_next"])
        self.assertIn("when.speaker", r["unverified"])
        self.assertIn("time", r["unverified"])
        self.assertNotIn("time 抢占", str(r["flags"]))

    def test_exact_frame_hold_is_not_shortened_by_display_rounding(self):
        question = next(e for e in self.plan["shots"][1]["beats"] if e["id"] == "when")
        question["hold"] = 8 / 24
        for available in (7, 8, 9):
            with self.subTest(available=available):
                self.take["events"]["when"]["end"] = (173 - available) / 24
                flags = compare(self.plan, self.take)["flags"]
                self.assertEqual("句尾至切镜仅" in str(flags), available < 8)

    def test_mismatched_observations(self):
        self.take["events"]["when"].update(speaker="唐姐", line="几点？")
        self.take["events"]["buzz"]["start"] = 13
        self.take["cut_frames"][0] = 35
        flags = str(compare(self.plan, self.take)["flags"])
        for key in ["实际镜长", "跨出实测镜界", "line", "speaker", "早于 why"]:
            self.assertIn(key, flags)

    def test_wrong_version_and_ambiguous_cuts_rejected(self):
        with self.assertRaisesRegex(ValueError, "plan_id"):
            compare(read("repair-15"), self.take)
        for override in [
            dict(fps=0),
            dict(frames=353.5),
            dict(cut_frames=[83, 173]),
            dict(cut_frames=[173, 83, 233]),
            dict(black_from=232),
            dict(events={"ghost": {}}),
            dict(events={"time": {"start": 3, "end": 20}}),
        ]:
            with self.subTest(override=override), self.assertRaises(ValueError):
                compare(self.plan, dict(self.take, **override))
