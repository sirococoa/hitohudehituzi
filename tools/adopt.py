"""選んだ問題をゲームのステージに加える。

使い方: python tools/adopt.py 12 15    puzzles/0012.json と 0015.json を末尾に加える
        python tools/adopt.py --check  保存した全問題が、今の設定でも解けるかを調べる
"""

import argparse
import json
from pathlib import Path

from bake_stages import FILE, ROOT, bake, save
from flock import judge
from generator import solved_by_tracing

PUZZLES = ROOT / "puzzles"


def rebuild(data):
    """今の設定で正解の形を作り直す。(問題, 注意点のリスト) を返す。"""
    old = data["stage"]
    stage = {key: old[key] for key in ("dogs", "fences", "answer", "ink_ratio")}
    try:
        flock = bake(stage)
    except RuntimeError as error:
        return None, [str(error)]
    notes = []
    if not judge(flock.sheep, old["target"])[0]:
        notes.append("試遊したときと正解の形が変わった")
    if solved_by_tracing(stage):
        notes.append("なぞるだけで解ける")
    stage["source"] = data["id"]
    return stage, notes


def rating_label(data):
    return f"評価{data['rating']}" if data["rating"] else "自作"


def load(folder, number):
    return json.loads((Path(folder) / f"{number:04d}.json").read_text())


def main():
    parser = argparse.ArgumentParser(description="選んだ問題をゲームのステージに加える")
    parser.add_argument("numbers", type=int, nargs="*", help="問題の番号")
    parser.add_argument("--check", action="store_true", help="保存した全問題を調べるだけで、加えない")
    parser.add_argument("--force", action="store_true", help="注意点があっても加える")
    args = parser.parse_args()
    if args.check:
        for path in sorted(PUZZLES.glob("*.json")):
            data = json.loads(path.read_text())
            _, notes = rebuild(data)
            print(f"{path.stem}: {rating_label(data)} {'、'.join(notes) or 'OK'}")
        return
    if not args.numbers:
        parser.error("問題の番号を指定してください")
    stages = json.loads(FILE.read_text())
    for number in args.numbers:
        if any(s.get("source") == number for s in stages):
            print(f"{number}: すでに加えてある")
            continue
        if not (PUZZLES / f"{number:04d}.json").exists():
            print(f"{number}: 見つからない")
            continue
        stage, notes = rebuild(load(PUZZLES, number))
        if stage is None or (notes and not args.force):
            print(f"{number}: 加えなかった({'、'.join(notes)})")
            continue
        stages.append(stage)
        print(f"{number}: ステージ{len(stages)}に加えた {'、'.join(notes)}")
    save(stages)


if __name__ == "__main__":
    main()
