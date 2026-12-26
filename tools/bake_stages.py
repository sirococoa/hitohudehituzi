"""stages.json の answer(想定する描き方)を動かし、target(正解の形)とインクの上限を書き込む。"""

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "hitohudehituzi"))

from flock import path_length, simulate  # noqa: E402

FILE = ROOT / "hitohudehituzi" / "stages.json"


def bake(stage):
    flock = simulate(stage["answer"], stage)
    if flock.timed_out:
        raise RuntimeError("時間内に羊が落ち着きません")
    stage["target"] = [[[round(x, 1), round(y, 1)] for x, y in g] for g in flock.groups]
    stage["ink"] = round(path_length(stage["answer"]) * stage["ink_ratio"])
    return flock


def save(stages):
    lines = ",\n".join(" " + json.dumps(s) for s in stages)
    FILE.write_text(f"[\n{lines}\n]\n")


if __name__ == "__main__":
    stages = json.loads(FILE.read_text())
    for number, stage in enumerate(stages, 1):
        flock = bake(stage)
        length = sum(path_length(g) for g in stage["target"])
        print(f"{number}: インク {stage['ink']} / 正解の長さ {length:.0f} / "
              f"群れ {len(flock.groups)} / 羊 {len(flock.sheep)} / {flock.frame}フレーム")
    save(stages)
