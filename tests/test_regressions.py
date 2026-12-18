"""Editorial failures that previously passed the example checks."""

import copy
import json
import subprocess
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from scripts.audit import audit  # noqa: E402
from scripts.plan import plan  # noqa: E402


class RegressionTests(unittest.TestCase):
    def setUp(self):
        self.p = json.loads(
            (ROOT / "references/example.json").read_text(encoding="utf8")
        )
        self.shots = self.p["shots"]
        self.ask = self.shots[1]["beats"][1]

    def conflict(self, fragment):
        self.assertIn(fragment, " | ".join(audit(self.p)["errors"]))

    def test_wrong_existing_actor(self):
        self.ask["identity"] = {"父亲声线": "中年男"}
        self.conflict("说话人")

    def test_early_reaction(self):
        self.shots[-1]["beats"][-1]["at"] = 0
        self.conflict("早于")

    def test_dialogue_in_prompt_has_drifted(self):
        self.p["prompt"] = self.p["prompt"].replace(
            "谁说我答应借了？", "你们先把剪刀放下吧。"
        )
        self.conflict("台词")

    def test_modified_timecode(self):
        self.p["prompt"] = self.p["prompt"].replace("00:36", "00:35")
        self.conflict("时间码")

    def test_end_of_episode_cannot_require_an_extra_shot(self):
        self.p["scope"] = "episode"
        self.shots[-1]["keep_next"] = True
        self.conflict("末镜")

    def test_anonymous_five_variations_do_not_count(self):
        self.p.update(
            scope="episode",
            hook={"at": 1, "what": "剪刀"},
            wins=[],
            cliffhanger="帘后是谁？",
            deleted=[{"plot": "雨伞" + p, "origin": "x"} for p in "！？，。、"],
        )
        self.conflict("五种")
        self.assertIn("预测来源", str(audit(self.p)["review"]))

    def test_excerpt_can_end_on_a_continuation(self):
        self.shots[-1]["keep_next"] = True
        self.assertIn("末镜", str(audit(self.p)["review"]))
        self.assertFalse(audit(self.p)["errors"])

    def test_invalid_types_are_not_real_evidence(self):
        cases = [
            ("assets", dict(prompt="@图片1", assets="@图片12")),
            ("chars", dict(chars="99")),
            ("measured", dict()),
            ("uses", dict()),
        ]
        for field, changes in cases:
            p = copy.deepcopy(self.p)
            p.update(changes)
            if field == "measured":
                p["shots"][1]["beats"][1].update(seconds=0.2, measured="false")
            if field == "uses":
                p["shots"][0]["beats"][0].update(uses=[" "])
            with self.subTest(field=field), self.assertRaisesRegex(ValueError, field):
                audit(p)

    def test_mix_references_and_number_boundaries(self):
        self.p.update(
            prompt="@图片1、{{Mixed 3}}、@视频 2",
            assets=["@图片12", "{{Mixed 4}}", "@视频2"],
        )
        r = audit(self.p)["errors"]
        self.assertEqual(len(r), 2)
        self.assertIn("图片1", str(r))
        self.assertIn("Mixed 3", str(r))

    def test_bad_beat_dependency(self):
        self.ask["after"] = ["not-present"]
        self.conflict("not-present")

    def test_duplicate_event_id(self):
        self.ask["id"] = "duplicate"
        self.shots[0]["beats"][0]["id"] = "duplicate"
        self.conflict("重复")

    def test_unknown_and_empty_fields_from_cli(self):
        for raw in (
            '{"duration":1,"duration":24}',
            '{"duration":NaN}',
            '{"scope":true}',
            "[]",
        ):
            result = subprocess.run(
                [sys.executable, "-B", str(ROOT / "scripts/audit.py"), "-"],
                input=raw,
                text=True,
                capture_output=True,
            )
            self.assertEqual(result.returncode, 2)
            self.assertNotIn("Traceback", result.stderr)

    def test_discrete_durations(self):
        self.p["lengths"] = [8, 16]
        r = plan(self.p, 8, 16)
        self.assertIn(r["segments"], [[8, 24], [16, 24]])
        self.p.update(range=[8, 16], segments=[12, 24])
        self.conflict("可选时长")

    def test_mandatory_and_forbidden_cuts(self):
        self.shots[1]["cut_after"] = True
        self.assertEqual(plan(self.p, 8, 24)["segments"], [8, 24])
        self.conflict("强制")
        self.shots[1]["keep_next"] = True
        with self.assertRaises(ValueError):
            plan(self.p, 8, 24)


if __name__ == "__main__":
    unittest.main()
