"""puzzles/ のJSONから、見比べるための画像を作り直す。画面は開かない。

使い方: python tools/make_sheets.py        画像がない問題だけ作る
        python tools/make_sheets.py --all  全部作り直す(羊の動きを変えた後など)
"""

import argparse
import json
import os
import sys
from pathlib import Path

os.environ.setdefault("PYXEL_HEADLESS_STEP", "1")
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "hitohudehituzi"))
sys.path.insert(0, str(ROOT / "tools"))

from main import Game  # noqa: E402
from maker import save_sheet  # noqa: E402


def main():
    parser = argparse.ArgumentParser(description="puzzles/ のJSONから画像を作り直す")
    parser.add_argument("--all", action="store_true", help="画像がある問題も作り直す")
    parser.add_argument("--dir", type=Path, default=ROOT / "puzzles", help="問題のフォルダ")
    args = parser.parse_args()
    game = None
    count = 0
    for path in sorted(args.dir.resolve().glob("*.json")):
        data = json.loads(path.read_text())
        image = path.with_name(f"{data['rating'] or 'm'}_{path.stem}.png")
        if image.exists() and not args.all:
            continue
        game = game or Game(headless=True)
        game.stages = [data["stage"]]
        game.load(0)
        save_sheet(game, data["strokes"][-1] if data["strokes"] else [], image)
        count += 1
    print(f"画像を{count}枚作った")


if __name__ == "__main__":
    main()
