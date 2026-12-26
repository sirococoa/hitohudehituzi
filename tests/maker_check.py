"""画面なしで問題作成ツールを操作し、クリアとスキップの保存内容を確かめる。

使い方: python tests/maker_check.py 出力フォルダ(空のフォルダ)
"""

import json
import os
import queue
import sys
from pathlib import Path

os.environ.setdefault("PYXEL_HEADLESS_STEP", "1")
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "hitohudehituzi"))
sys.path.insert(0, str(ROOT / "tools"))

import pyxel  # noqa: E402

from generator import Options, make_puzzle  # noqa: E402
from maker import Maker  # noqa: E402

out = Path(sys.argv[1]).resolve()
assert not list(out.glob("*.json")), "空のフォルダを指定する"
source = queue.Queue()
seed = 0
while source.qsize() < 3:
    stage, _ = make_puzzle(seed)
    if stage:
        source.put(stage)
    seed += 1
maker = Maker(source, out, Options(), headless=True)


def tick(x, y, press=None, key=None):
    pyxel.set_mouse_pos(x, y)
    if press is not None:
        pyxel.set_btn(pyxel.MOUSE_BUTTON_LEFT, press)
    if key:
        pyxel.set_btn(key, True)
    maker.update()
    maker.draw()
    pyxel.flip()
    if key:
        pyxel.set_btn(key, False)


def shot(name):
    pyxel.screen.save(str(out / f"screen-{name}.png"), 1)


def stroke(points):
    tick(*points[0], True)
    for p in points[1:]:
        tick(*p)
    tick(*points[-1], False)
    for _ in range(700):
        if maker.state != 1:
            break
        tick(*points[-1])


def load(number):
    return json.loads((out / f"{number:04d}.json").read_text())


tick(5, 5)
assert maker.ready
answer = maker.stage["answer"]
shot("play")
stroke(answer[:len(answer) // 2])
assert maker.result is None
stroke(answer)
assert maker.result == "clear", maker.state
shot("rate")
x, y, w, h = maker.rating_box(4)
tick(x + 5, y + 5, True)
tick(x + 5, y + 5, False)
first = load(1)
assert (first["rating"], first["result"], first["retries"]) == (4, "clear", 1)
assert len(first["strokes"]) == 2 and (out / "4_0001.png").exists()

tick(5, 5)  # 1本描いてからスキップし、キーで評価する
stroke(maker.stage["answer"][:8])
tick(210, 298, True)
tick(210, 298, False)
assert maker.result == "skip"
tick(5, 5, key=pyxel.KEY_2)
second = load(2)
assert (second["rating"], second["result"], len(second["strokes"])) == (2, "skip", 1)

tick(5, 5)  # 何も描かずにスキップする
tick(210, 298, True)
tick(210, 298, False)
tick(5, 5, key=pyxel.KEY_1)
assert load(3)["strokes"] == [] and load(3)["retries"] == 0
assert not maker.ready
print("OK", out)
