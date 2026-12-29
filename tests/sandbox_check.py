"""画面なしでサンドボックスを操作し、配置から保存、読み込みまでを確かめる。

使い方: python tests/sandbox_check.py 出力フォルダ(空のフォルダ)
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

from flock import judge, path_length, resample, simulate  # noqa: E402
from generator import make_puzzle  # noqa: E402
from sandbox import MODES, Sandbox  # noqa: E402

out = Path(sys.argv[1]).resolve()
assert not list(out.glob("*.json")), "空のフォルダを指定する"
source = queue.Queue()
box = Sandbox(source, out, headless=True)
data = lambda: box.document.data  # noqa: E731


def tick(x, y, press=None, button=pyxel.MOUSE_BUTTON_LEFT):
    pyxel.set_mouse_pos(x, y)
    if press is not None:
        pyxel.set_btn(button, press)
    box.update()
    box.draw()
    pyxel.flip()


def click(x, y, button=pyxel.MOUSE_BUTTON_LEFT):
    tick(x, y, True, button)
    tick(x, y, False, button)


def drag(points):
    tick(*points[0], True)
    for p in points[1:]:
        tick(*p)
    tick(*points[-1], False)


def key(name):
    pyxel.set_btn(getattr(pyxel, name), True)
    tick(300, 290)
    pyxel.set_btn(getattr(pyxel, name), False)
    tick(300, 290)


def mode(name):
    i = [m[0] for m in MODES].index(name)
    x, y, w, h = box.mode_box(i)
    click(x + 5, y + 5)
    assert box.mode == name


def press(label):
    for (x, y, w, h), text, _, _ in box.actions:
        if text.startswith(label):
            click(x + 5, y + 5)
            return
    raise AssertionError(label)


def wait():
    for _ in range(3000):
        if not box.playing and not box.inspection:
            return
        tick(300, 290)
    raise AssertionError("終わらない")


def shot(name):
    tick(300, 290)
    pyxel.screen.save(str(out / f"screen-{name}.png"), 2)


# 配置する
mode("dog")
click(120, 160)
click(60, 60)
assert len(data()["dogs"]) == 2
mode("fence")
drag([(80, 105), (120, 105), (160, 105)])
assert data()["fences"] == [[80, 105, 160, 105]]
mode("runner")
for p in ((200, 40), (200, 90), (170, 90), (170, 90)):
    click(*p)
assert len(data()["dogs"][2]["path"]) == 3 and not box.pending

# 選んで動かす、範囲を変える、消す
mode("select")
drag([(120, 160), (118, 158), (120, 165)])
assert data()["dogs"][0]["path"] == [[120, 165]]
drag([(170, 165), (190, 165)])
assert data()["dogs"][0]["radius"] == 70
drag([(120, 105), (120, 95)])
assert data()["fences"] == [[80, 95, 160, 95]]
click(60, 60, pyxel.MOUSE_BUTTON_RIGHT)
assert len(data()["dogs"]) == 2

# 元に戻す、やり直す。戻してから編集すると、やり直しは消える
press("元に戻す")
assert len(data()["dogs"]) == 3
press("やり直す")
assert len(data()["dogs"]) == 2
key("KEY_Z")
key("KEY_Y")
assert len(data()["dogs"]) == 2

# がたついた線を描き、なめらかにする
mode("draw")
wobble = [(x, y + (3 if i % 2 else -3)) for i, (x, y) in enumerate(resample([(45, 150), (195, 150)], 5))]
drag(wobble)
assert box.playing
drawn = data()["stroke"]
wait()
assert box.report
shot("drawn")
press("なめらか")
assert box.playing, "なめらかにした後、羊を動かし直す"
assert path_length(data()["stroke"]) < path_length(drawn) - 5
press("再生")  # 動いている間は「最後まで」
assert not box.playing
wait()
shot("smoothed")
key("KEY_Z")
assert data()["stroke"] == drawn
key("KEY_Y")
assert data()["stroke"] != drawn
wait()

# 配置を変えると、同じ線で動かし直す
mode("select")
before = box.flock.groups
drag([(120, 165), (120, 170)])
wait()
assert box.flock.groups != before
shot("select")

# 保存する
press("問題作成")
saved = json.loads((out / "0001.json").read_text())
stage = saved["stage"]
assert (out / "m_0001.png").exists() and saved["rating"] is None
assert stage["answer"] == data()["stroke"] and stage["dogs"] == data()["dogs"]
assert judge(simulate(stage["answer"], stage).sheep, stage["target"])[0]
assert path_length(stage["answer"]) <= stage["ink"]
assert not box.playing and box.flock.sheep, "保存しても最終状態の表示は残る"

# 線に柵を重ねると、作成できない
mode("fence")
drag([(100, 130), (100, 150), (100, 175)])
assert not box.stroke_ok
press("問題作成")
assert not (out / "0002.json").exists()

# 読み込む。元に戻すこともできる
current = json.dumps(data())
press("読み込み")
assert box.entries
shot("list")
(x, y, w, h), entry = next(iter(box.shown_entries()))
click(x + 10, y + 10)
assert box.entries is None and data()["dogs"] == entry[2]["dogs"]
assert data()["stroke"] == entry[2]["answer"]
wait()
assert judge(box.flock.sheep, entry[2]["target"])[0]
shot("imported")
key("KEY_Z")
assert json.dumps(data()) == current

# 全部消しても戻せる
press("全部消す")
assert data() == {"dogs": [], "fences": [], "stroke": []}
press("問題作成")
press("なめらか")
key("KEY_Z")
assert json.dumps(data()) == current

# ランダムに作る。できるまで待ち、待つ間はやめられる
press("ランダム")
assert box.waiting
shot("random-wait")
assert box.waiting and json.dumps(data()) == current
key("KEY_ESCAPE")
assert not box.waiting and json.dumps(data()) == current
stage = next(s for s, _ in map(make_puzzle, range(700)) if s)
key("KEY_R")
assert box.waiting
source.put(stage)
tick(300, 290)
assert not box.waiting and box.mode == "select"
assert data() == {"dogs": stage["dogs"], "fences": stage["fences"], "stroke": stage["answer"]}
wait()
assert judge(box.flock.sheep, stage["target"])[0]
shot("random")

# 手直しして保存する。元に戻すと、手直し前、ランダムにする前の順に戻る
generated = json.dumps(data())
x, y = data()["dogs"][0]["path"][0]
drag([(x, y), (x + 4, y + 4), (x + 8, y + 4)])
assert data()["dogs"][0]["path"][0] == [x + 8, y + 4]
wait()
if box.stroke_ok and box.flock.settled:
    before = {p.name for p in out.glob("*.json")}
    press("問題作成")
    name, = {p.name for p in out.glob("*.json")} - before
    saved = json.loads((out / name).read_text())
    assert saved["imported_from"] == f"random {stage['seed']}"
    assert saved["stage"]["dogs"] == data()["dogs"]
shot("random-edited")
key("KEY_Z")
assert json.dumps(data()) == generated
key("KEY_Z")
assert json.dumps(data()) == current
print("OK", out)
