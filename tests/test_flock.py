import json
import math
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "hitohudehituzi"))

from flock import crosses, judge, path_length, resample, simulate  # noqa: E402

STAGES = json.loads((ROOT / "hitohudehituzi" / "stages.json").read_text())


def traces(stage):
    """正解の線を、インクが足りる範囲でなぞった線を、開始位置を変えながら返す。"""
    for line in stage["target"]:
        points = resample(line, 2)
        for start in range(0, len(points), 4):
            used = [points[start]]
            for p in points[start + 1:]:
                if path_length(used + [p]) > stage["ink"]:
                    break
                used.append(p)
            if len(used) > 5:
                yield used


class StageTest(unittest.TestCase):
    def test_answer_clears(self):
        for number, stage in enumerate(STAGES, 1):
            with self.subTest(stage=number):
                flock = simulate(stage["answer"], stage)
                self.assertFalse(flock.timed_out)
                self.assertTrue(judge(flock.sheep, stage["target"])[0], "正解の形が古い可能性がある")
                self.assertLessEqual(path_length(stage["answer"]), stage["ink"])

    def test_slightly_different_stroke_clears(self):
        for number, stage in enumerate(STAGES, 1):
            for dx, dy in ((2, 0), (-2, 0), (0, 2), (0, -2)):
                with self.subTest(stage=number, shift=(dx, dy)):
                    stroke = [(x + dx, y + dy) for x, y in stage["answer"]]
                    self.assertTrue(judge(simulate(stroke, stage).sheep, stage["target"])[0])

    def test_reversed_stroke_clears(self):
        for number, stage in enumerate(STAGES, 1):
            with self.subTest(stage=number):
                flock = simulate(stage["answer"][::-1], stage)
                self.assertTrue(judge(flock.sheep, stage["target"])[0])

    def test_tracing_the_target_does_not_clear(self):
        for number, stage in enumerate(STAGES, 1):
            with self.subTest(stage=number):
                for stroke in traces(stage):
                    self.assertFalse(judge(simulate(stroke, stage).sheep, stage["target"])[0])


class FlockTest(unittest.TestCase):
    def test_same_stroke_gives_same_result(self):
        for stage in STAGES:
            a, b = (simulate(stage["answer"], stage) for _ in range(2))
            self.assertEqual(a.groups, b.groups)

    def test_flock_never_passes_through_a_fence(self):
        for stage in STAGES:
            for group in simulate(stage["answer"], stage).groups:
                for p, q in zip(group, group[1:]):
                    for fence in stage["fences"]:
                        self.assertIsNone(crosses(p, q, fence))

    def test_flock_without_dogs_stays(self):
        stroke = [(50, 50), (150, 50), (150, 150)]
        flock = simulate(stroke, {"dogs": [], "fences": []})
        self.assertEqual(flock.groups, [resample(stroke, 4.0)])

    def test_stroke_through_dog_center_goes_around(self):
        stage = {"dogs": [{"path": [[120, 120]], "radius": 40}], "fences": []}
        flock = simulate([(40, 120), (200, 120)], stage)
        self.assertFalse(flock.timed_out)
        self.assertEqual(len(flock.groups), 1)
        self.assertTrue(all(math.dist(p, (120, 120)) > 35 for p in flock.sheep))


if __name__ == "__main__":
    unittest.main()
