"""画面なしで全問題を実際のマウス操作で遊び、途中の画面をPNGで保存する。

使い方: python tests/play_check.py 出力フォルダ
"""

import os
import sys
from pathlib import Path

os.environ.setdefault("PYXEL_HEADLESS_STEP", "1")
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "hitohudehituzi"))

import pyxel  # noqa: E402

from flock import resample  # noqa: E402
from main import CLEAR, DRAW, FAIL, RUN, App  # noqa: E402

out = Path(sys.argv[1]).resolve()
out.mkdir(parents=True, exist_ok=True)
app = App(headless=True)
game = app.game


def tick(x, y, press=None):
    pyxel.set_mouse_pos(x, y)
    if press is not None:
        pyxel.set_btn(pyxel.MOUSE_BUTTON_LEFT, press)
    app.update()
    app.draw()
    pyxel.flip()


def shot(name):
    pyxel.screen.save(str(out / f"{game.index + 1}-{name}.png"), 1)


def stroke(points):
    tick(*points[0], True)
    for p in points[1:]:
        tick(*p)


def finish(p, name=None):
    tick(*p, False)
    assert game.state == RUN, game.state
    for i in range(700):
        if game.state != RUN:
            return
        tick(*p)
        if name and i == 25:
            shot(name)
    raise AssertionError("判定されない")


def click(button):
    tick(button.x, button.y, True)
    tick(button.x, button.y, False)


def title_shot(name):
    pyxel.screen.save(str(out / f"0-title-{name}.png"), 1)


# タイトルで線が羊に変わり、どこを押してもゲームへ移る。押しただけでは線は描かれない
for frame in range(1, 281):
    tick(200, 220)
    if frame in (70, 160, 280):
        title_shot(frame)
assert app.title
tick(30, 30, True)
for i in range(12):
    tick(30 + i, 30)
title_shot("fade")
for i in range(30):
    tick(42 + i, 30)
assert app.title is None and game.state == DRAW and not game.stroke
tick(72, 30, False)

for number in range(len(game.stages)):
    assert game.index == number
    points = resample(game.stage["answer"], 5)
    tick(*points[0])
    shot("a-start")

    stroke(points[:len(points) // 2])  # 半分だけ描くと失敗する
    finish(points[len(points) // 2])
    assert game.state == FAIL, number
    shot("b-fail")

    stroke(points)  # 失敗の画面から、そのまま描き直す
    assert game.state == DRAW and game.previous
    shot("c-draw")
    finish(points[-1], "d-run")
    assert game.state == CLEAR, number
    for _ in range(20):
        tick(*points[-1])
    shot("e-clear")
    click(game.next_button)

# 柵をまたごうとしても、手前で止まる
game.load(2)
stroke([(120, 90), (120, 100), (120, 130)])
assert game.stroke[-1][1] < 105
tick(120, 130, False)

# 動いている途中で描き直せる。インクは上限で止まる
game.load(0)
stroke(resample([(20, 30), (220, 30)], 5))
assert abs(game.used - game.stage["ink"]) < 0.01
tick(220, 30, False)
tick(220, 30)
assert game.state == RUN
tick(30, 60, True)
assert game.state == DRAW and game.drawing
print("OK", out)
