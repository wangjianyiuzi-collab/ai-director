"""Standalone behavioral tests. Run from any directory with Python 3.9+."""

import itertools
import json
import re
import subprocess
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
REF = ROOT / "references"
sys.path.insert(0, str(ROOT))
from scripts.audit import audit  # noqa: E402
from scripts.plan import plan  # noqa: E402


class DirectorTests(unittest.TestCase):
    def setUp(self):
        self.p = json.loads((REF / "example.json").read_text(encoding="utf8"))

    def test_camera_options(self):
        rows = [
            x.strip("|").split("|")
            for x in (REF / "camera.md").read_text(encoding="utf8").splitlines()
            if re.match(r"^\|\d", x)
        ]
        self.assertEqual([x[0] for x in rows], [f"{i:02d}" for i in range(1, 41)])
        for i in (1, 4, 5):
            self.assertEqual(
                len({x[i] for x in rows if len(x) == 6 and x[i].strip()}), 40
            )

    def test_links(self):
        for file in [
            ROOT / "README.md",
            ROOT / "SKILL.md",
            *REF.glob("*.md"),
            *ROOT.glob("examples/*.md"),
            *ROOT.glob("tests/*.md"),
        ]:
            for link in re.findall(r"\]\(([^)]+)\)", file.read_text(encoding="utf8")):
                if "://" not in link:
                    self.assertTrue((file.parent / link.split("#")[0]).exists(), link)

    def test_two_versions(self):
        long = (
            (REF / "long.md")
            .read_text(encoding="utf8")
            .split("```text")[1]
            .split("```")[0]
            .strip()
        )
        self.assertEqual(len(long), 1941)
        self.assertFalse(audit(dict(self.p, prompt=long, chars=[1900, 2000]))["errors"])
        for text in (long, self.p["prompt"]):
            parts = text.split("【镜")[1:]
            self.assertEqual(len(parts), len(self.p["shots"]))
            for i, (block, shot) in enumerate(zip(parts, self.p["shots"]), 1):
                a, b = shot["start"], shot["end"]
                self.assertTrue(
                    block.startswith(
                        f"{i}｜段内 {a:02}–{b:02} 秒｜全片 00:{a + 12:02}–00:{b + 12:02}"
                    )
                )
                self.assertEqual(
                    re.findall("“([^”]+)”", block)[:1],
                    [e["line"] for e in shot["beats"] if "line" in e],
                )
                self.assertEqual(sum(e["seconds"] for e in shot["beats"]), b - a)

    def test_optimal(self):
        # Compare against exhaustive partitions, including impossible ranges.
        for spans in [(4, 4, 4, 4, 4, 4), (5, 4, 2, 2, 4), (3.5, 2.5, 5, 3, 5, 2)]:
            ends = [0, *itertools.accumulate(spans)]
            inner = ends[1:-1]
            for lo, hi in [(5, 9), (8, 10), (6, 8), (7, 12), (3, 5), (13, 20)]:
                for keep in [None, *inner]:
                    shots = [
                        {"start": a, "end": b, "keep_next": b == keep}
                        for a, b in zip(ends, ends[1:])
                    ]
                    data = dict(scope="excerpt", duration=ends[-1], shots=shots)
                    options = []
                    for n in range(len(inner) + 1):
                        for subset in itertools.combinations(inner, n):
                            cuts = [0, *subset, ends[-1]]
                            lengths = [b - a for a, b in zip(cuts, cuts[1:])]
                            if keep not in subset and all(
                                lo <= x <= hi for x in lengths
                            ):
                                options.append(
                                    (len(lengths), sum(x * x for x in lengths))
                                )
                    if not options:
                        with self.assertRaises(ValueError):
                            plan(data, lo, hi)
                        continue
                    result = plan(data, lo, hi)
                    cuts = [0, *result["segments"]]
                    self.assertNotIn(keep, cuts)
                    self.assertEqual(
                        (
                            len(cuts) - 1,
                            sum((b - a) ** 2 for a, b in zip(cuts, cuts[1:])),
                        ),
                        min(options),
                    )
                    self.assertFalse(audit(dict(data, **result))["errors"])

    def test_keep_next(self):
        self.p["shots"][1]["keep_next"] = True
        self.p.update(segments=[8, 16, 24], range=[8, 10])
        self.assertIn("连拍", str(audit(self.p)["errors"]))
        with self.assertRaises(ValueError):
            plan(self.p, 8, 10)

    def test_assets(self):
        self.p.update(prompt="@图片 1 @音频2", assets=["@图片1"])
        self.assertEqual(audit(self.p)["errors"], ["缺引用 @音频2"])

    def test_stdin(self):
        for script, options, code in [
            ("plan", ["--seconds", "8", "10"], 0),
            ("plan", ["--seconds", "0", "5"], 2),
            ("audit", [], 0),
        ]:
            r = subprocess.run(
                [
                    sys.executable,
                    "-B",
                    str(ROOT / "scripts" / (script + ".py")),
                    "-",
                    *options,
                ],
                text=True,
                capture_output=True,
                input=json.dumps(self.p),
            )
            self.assertEqual(r.returncode, code, r.stderr)
            if not code and script == "plan":
                self.assertEqual(json.loads(r.stdout)["segments"], [8, 16, 24])


if __name__ == "__main__":
    unittest.main()
