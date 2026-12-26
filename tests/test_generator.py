import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "hitohudehituzi"))
sys.path.insert(0, str(ROOT / "tools"))

from flock import judge, path_length, simulate  # noqa: E402
from generator import Options, make_puzzle  # noqa: E402


class GeneratorTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.puzzles = [s for s, _ in map(make_puzzle, range(700)) if s]

    def test_puzzles_are_solvable(self):
        self.assertGreater(len(self.puzzles), 3)
        for stage in self.puzzles:
            with self.subTest(seed=stage["seed"]):
                self.assertTrue(judge(simulate(stage["answer"], stage).sheep, stage["target"])[0])
                self.assertLessEqual(path_length(stage["answer"]), stage["ink"])

    def test_same_seed_gives_same_puzzle(self):
        for stage in self.puzzles[:3]:
            self.assertEqual(make_puzzle(stage["seed"])[0], stage)

    def test_counts_follow_options(self):
        options = Options(dogs=(1, 1), fences=(1, 1), runners=(1, 1))
        found = [s for s, _ in (make_puzzle(n, options) for n in range(500)) if s]
        self.assertTrue(found)
        for stage in found:
            self.assertEqual(sorted(len(d["path"]) > 1 for d in stage["dogs"]), [False, True])
            self.assertEqual(len(stage["fences"]), 1)


if __name__ == "__main__":
    unittest.main()
