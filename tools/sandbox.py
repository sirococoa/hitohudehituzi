"""問題作成用サンドボックス。犬と柵を自由に置き、線を描いて問題を作る。

使い方: python tools/sandbox.py [--dogs 1-3] [--fences 0-2] [--runners 0-1] [--seed 数]

- 描く: 線を描くと羊が動く。配置を変えると、同じ線で自動的に動かし直す
- 選ぶ: ドラッグで移動。犬の円の縁か、ホイールで範囲を変える。右クリックかDeleteで消す
- 犬: クリックで置く
- 動く犬: クリックで道の点を順に置き、最後の点をもう一度クリックするかEnterで決める
- 柵: ドラッグで置く
- ランダム: 問題をランダムに作って置く。そのまま手直しできる。数は起動時の指定で絞る
- 問題作成: 今の最終状態を正解として puzzles/ に保存する
"""

import argparse
import copy
import dataclasses
import datetime
import json
import math
import queue
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "hitohudehituzi"))
sys.path.insert(0, str(ROOT / "tools"))

import pyxel  # noqa: E402

from config import FLOCK, JUDGE  # noqa: E402
from flock import FIELD, Flock, path_length, target_points  # noqa: E402
from generator import drawable, inspect_steps, round_points  # noqa: E402
from main import (COL_BUTTON, COL_DOG, COL_FENCE, COL_GRASS, COL_INK, COL_MISS,  # noqa: E402
                  COL_OK, COL_PANEL, MIN_STROKE, RUN, Game)
from maker import add_generator_arguments, next_id, save_sheet, start_generator  # noqa: E402
from sandbox_model import MIN_FENCE, Document, clamp, load_entries, smooth  # noqa: E402

SIZE = (400, 300)
FONT = Path(pyxel.__file__).parent / "examples" / "assets" / "umplus_j10r.bdf"
COL_TEXT = 7
COL_BAD = 14  # 問題があるときの文字
NEW_RADIUS = 50
CHECK_SECONDS = 0.006  # 1フレームのうち、弱点の検査に使う時間
COLUMNS, ROWS = 4, 3   # 読み込み画面の並び

MODES = [("draw", "描く D", "KEY_D"), ("select", "選ぶ V", "KEY_V"), ("dog", "犬 1", "KEY_1"),
         ("runner", "動く犬 2", "KEY_2"), ("fence", "柵 3", "KEY_3")]
HINTS = {
    "draw": "なぞって離すと羊が動く",
    "select": "ドラッグ:移動 円の縁/ホイール:範囲 右クリック:削除",
    "dog": "クリックで犬を置く",
    "runner": "クリックで道の点を置き、最後の点を再クリックで決定",
    "fence": "ドラッグで柵を置く",
}


class Sandbox(Game):
    def __init__(self, source, folder, headless=False):
        self.source = source     # ランダムに作った問題が入るキュー
        self.waiting = False     # ランダムな問題ができるのを待っているか
        self.folder = Path(folder).resolve()
        self.folder.mkdir(parents=True, exist_ok=True)
        self.document = Document()
        self.mode = "draw"
        self.selected = None
        self.dragging = None     # (つかんだ部分, 開始位置, 元のdata)
        self.new_fence = None    # 置いている途中の柵
        self.pending = []        # 置いている途中の、動く犬の道
        self.imported = None     # 読み込んだ問題の出どころ
        self.entries = None      # 読み込み画面に出す問題。Noneなら閉じている
        self.page = 0
        self.inspection = None
        self.report = None       # 検査の結果
        self.message = ("", COL_TEXT)
        super().__init__(headless=headless, size=SIZE, quit_key=pyxel.KEY_NONE)
        self.font = pyxel.Font(str(FONT))
        self.actions = [
            ((324, 6, 70, 18), "再生 Space", ("KEY_SPACE",), self.replay_or_finish),
            ((324, 28, 70, 18), "なめらか S", ("KEY_S",), self.smooth),
            ((324, 50, 70, 18), "元に戻す Z", ("KEY_Z",), lambda: self.step(-1)),
            ((324, 72, 70, 18), "やり直す Y", ("KEY_Y",), lambda: self.step(1)),
            ((324, 94, 70, 18), "線を消す X", ("KEY_X",), self.clear_stroke),
            ((246, 118, 70, 18), "全部消す", (), self.clear_all),
            ((324, 118, 70, 18), "読み込み I", ("KEY_I",), self.open_list),
            ((246, 140, 148, 18), "ランダム R", ("KEY_R",), self.request_random),
            ((246, 162, 148, 20), "問題作成 Enter", ("KEY_RETURN", "KEY_RETURN2"), self.create),
        ]

    # 羊の動き

    def load(self, index):
        """ゲームの問題読み込みの代わりに、編集中の内容を表示する。"""
        self.reset()

    def reset(self):
        """羊を消し、犬を最初の位置に戻す。"""
        data = self.document.data
        self.stage = {"dogs": data["dogs"], "fences": data["fences"], "ink": float("inf")}
        self.target = []
        self.wait()
        self.previous = []
        self.inspection = self.report = None

    @property
    def stroke_ok(self):
        data = self.document.data
        return drawable(data["stroke"], data["fences"])

    def replay(self):
        self.reset()
        stroke = self.document.data["stroke"]
        if not stroke:
            return
        if not self.stroke_ok:
            self.say("線が柵にかかっているので動かせない", COL_BAD)
            return
        self.flock = Flock(stroke, self.stage["dogs"], self.stage["fences"])
        self.state = RUN

    def replay_or_finish(self):
        """動いている間に押すと、最後まで進める。"""
        if self.playing:
            while not self.flock.done:
                self.flock.update()
            self.cuts = []
            self.settle()
        else:
            self.replay()

    @property
    def playing(self):
        return self.state == RUN and not self.flock.done

    def settle(self):
        if self.flock.timed_out and not self.flock.settled:
            self.say("羊が落ち着かないので、問題にできない", COL_BAD)
            return
        self.inspection = inspect_steps(self.puzzle())

    def puzzle(self):
        data = copy.deepcopy(self.document.data)
        return {"dogs": data["dogs"], "fences": data["fences"], "answer": data["stroke"],
                "target": [round_points(g) for g in self.flock.groups]}

    def inspect(self, limit):
        """弱点の検査を、limit秒だけ進める。"""
        until = time.monotonic() + limit
        while self.inspection and time.monotonic() < until:
            try:
                next(self.inspection)
            except StopIteration as result:
                self.report = result.value
                self.inspection = None

    # 編集

    def say(self, text, color=COL_TEXT):
        self.message = (text, color)

    def changed(self, tag=None):
        if self.document.commit(tag):
            self.say("")
            self.replay()

    def step(self, direction):
        if self.pending:
            self.pending = []
            return
        if self.document.move(direction):
            self.selected = None
            self.say("元に戻した" if direction < 0 else "やり直した")
            self.replay()

    def smooth(self):
        stroke = self.document.data["stroke"]
        if not stroke:
            self.say("先に線を描く", COL_BAD)
            return
        smoothed = smooth(stroke)
        if self.stroke_ok and not drawable(smoothed, self.document.data["fences"]):
            self.say("なめらかにすると線が柵にかかる", COL_BAD)
            return
        self.document.data["stroke"] = smoothed
        self.changed()

    def clear_stroke(self):
        self.document.data["stroke"] = []
        self.changed()

    def clear_all(self):
        self.document.data = {"dogs": [], "fences": [], "stroke": []}
        self.selected = self.imported = None
        self.pending = []
        self.changed()

    def delete(self, hit):
        self.document.delete(hit)
        self.selected = None
        self.changed()

    def set_mode(self, mode):
        self.mode = mode
        self.pending = []
        if mode == "draw":
            self.selected = None

    def release(self):
        """描き終えた線を保存し、羊を動かす。"""
        self.drawing = False
        if path_length(self.stroke) < MIN_STROKE:
            self.replay()
            return
        self.document.data["stroke"] = round_points(self.stroke)
        self.document.commit()
        self.say("")
        self.replay()

    def finish_runner(self):
        path, self.pending = self.pending, []
        self.document.data["dogs"].append({"path": path, "radius": NEW_RADIUS})
        self.selected = ("point", len(self.document.data["dogs"]) - 1, 0)
        self.changed()

    # 保存と読み込み

    def create(self):
        if self.pending:
            self.finish_runner()
            return
        if not self.document.data["stroke"] or not self.stroke_ok:
            self.say("羊が動く線を描いてから作成する", COL_BAD)
            return
        if self.state != RUN:
            self.replay()
        if self.playing:
            self.replay_or_finish()
        if not self.flock.settled:
            return
        self.inspect(float("inf"))
        ratio, traced, fragile = self.report
        report = self.report
        stage = self.puzzle()
        stage.update(ink_ratio=ratio, ink=round(path_length(stage["answer"]) * ratio))
        number = next_id(self.folder)
        name = f"{number:04d}"
        data = {
            "id": number, "rating": None, "result": "made", "seconds": None, "retries": None,
            "created": datetime.datetime.now().astimezone().isoformat(timespec="seconds"),
            "stage": stage, "strokes": [stage["answer"]], "seed": None, "kind": "sandbox",
            "imported_from": self.imported, "traced": traced, "fragile": fragile,
            "flock": dataclasses.asdict(FLOCK), "judge": dataclasses.asdict(JUDGE),
        }
        finished = self.flock
        self.target = target_points(stage["target"])
        save_sheet(self, stage["answer"], self.folder / f"m_{name}.png")
        (self.folder / f"{name}.json").write_text(json.dumps(data, ensure_ascii=False) + "\n")
        self.reset()
        self.flock, self.state, self.report = finished, RUN, report
        self.timer = 100
        self.say(f"{number}番として保存した", COL_OK)
        print(f"m_{name}.png を保存した", flush=True)

    def open_list(self):
        self.entries = load_entries()
        self.page = 0
        self.pending = []

    def import_entry(self, entry):
        label, source, stage = entry
        self.entries = None
        self.put(stage, source)
        self.say(f"{label}を読み込んだ")

    def put(self, stage, source):
        """編集中の内容を、stageに置き換える。元に戻すこともできる。"""
        self.document.replace(stage)
        self.imported = source
        self.selected = None
        self.replay()

    # ランダム生成

    def request_random(self):
        self.pending = []
        self.waiting = True
        self.say("ランダムに作っている(クリックかEscでやめる)")
        self.receive()

    def receive(self):
        """できた問題があれば置き、手直しできるように「選ぶ」にする。"""
        try:
            stage = self.source.get_nowait()
        except queue.Empty:
            return
        self.waiting = False
        self.put(stage, f"random {stage['seed']}")
        self.set_mode("select")
        self.say("ランダムに作った。手直しできる")

    # 入力

    def update(self):
        self.timer += 1
        if self.entries is not None:
            self.update_list()
            return
        if self.waiting:
            if pyxel.btnp(pyxel.KEY_ESCAPE) or pyxel.btnp(pyxel.MOUSE_BUTTON_LEFT):
                self.waiting = False
                self.say("ランダムに作るのをやめた")
            else:
                self.receive()
            return
        x, y = pyxel.mouse_x, pyxel.mouse_y
        busy = self.drawing or self.dragging or self.new_fence
        if not busy:
            self.update_keys()
            if self.entries is not None:
                return
        if pyxel.btnp(pyxel.MOUSE_BUTTON_LEFT) and not busy:
            if x < FIELD and y < FIELD:
                self.press(x, y)
            else:
                self.press_panel(x, y)
        elif busy:
            self.hold(x, y, pyxel.btn(pyxel.MOUSE_BUTTON_LEFT))
        elif pyxel.btnp(pyxel.MOUSE_BUTTON_RIGHT) and x < FIELD and y < FIELD:
            hit = self.document.pick(x, y)
            if hit and self.mode != "draw":
                self.delete(hit)
        elif pyxel.mouse_wheel and self.selected and self.selected[0] in ("point", "ring", "path"):
            i = self.selected[1]
            self.document.set_radius(i, self.document.data["dogs"][i]["radius"] + pyxel.mouse_wheel * 2)
            self.changed(tag=("wheel", i))
        self.advance()

    def advance(self):
        if self.playing:
            self.run_flock()
        elif self.inspection:
            self.inspect(CHECK_SECONDS)

    def run_flock(self):
        self.flock.update()
        self.cuts = [(x, y, t - 1) for x, y, t in self.cuts if t > 1]
        self.cuts += [(x, y, 20) for x, y in self.flock.cuts]
        if self.flock.done:
            self.cuts = []
            self.settle()

    def update_keys(self):
        for mode, _, key in MODES:
            if pyxel.btnp(getattr(pyxel, key)):
                self.set_mode(mode)
        if pyxel.btnp(pyxel.KEY_Z) and pyxel.btn(pyxel.KEY_SHIFT):
            self.step(1)
            return
        for _, _, keys, action in self.actions:
            if any(pyxel.btnp(getattr(pyxel, key)) for key in keys):
                action()
                return
        if pyxel.btnp(pyxel.KEY_ESCAPE):
            self.pending = []
            self.selected = None
        if self.selected and (pyxel.btnp(pyxel.KEY_DELETE) or pyxel.btnp(pyxel.KEY_BACKSPACE)):
            self.delete(self.selected)

    def press_panel(self, x, y):
        for i, (mode, _, _) in enumerate(MODES):
            if self.inside(self.mode_box(i), x, y):
                self.set_mode(mode)
                return
        for box, _, _, action in self.actions:
            if self.inside(box, x, y):
                action()
                return

    def press(self, x, y):
        if self.mode == "draw":
            self.reset()
            self.begin(x, y)
            if not self.drawing:
                self.replay()
            return
        if self.pending:
            if math.dist(self.pending[-1], (x, y)) <= 8:
                self.finish_runner()
            else:
                self.pending.append(clamp(x, y))
            return
        hit = self.document.pick(x, y, points_only=self.mode != "select")
        self.selected = hit
        if hit:
            self.dragging = (hit, (x, y), copy.deepcopy(self.document.data))
        elif self.mode == "dog":
            self.document.data["dogs"].append({"path": [clamp(x, y)], "radius": NEW_RADIUS})
            self.selected = ("point", len(self.document.data["dogs"]) - 1, 0)
            self.changed()
        elif self.mode == "runner":
            self.pending = [clamp(x, y)]
        elif self.mode == "fence":
            self.new_fence = clamp(x, y) * 2

    def hold(self, x, y, pressed):
        if self.drawing:
            if pressed:
                self.extend(x, y)
            else:
                self.release()
        elif self.new_fence:
            if pressed:
                self.new_fence[2:] = clamp(x, y)
                return
            fence, self.new_fence = self.new_fence, None
            if math.dist(fence[:2], fence[2:]) >= MIN_FENCE:
                self.document.data["fences"].append(fence)
                self.selected = ("fence", len(self.document.data["fences"]) - 1, None)
                self.changed()
        elif pressed:
            hit, start, original = self.dragging
            if (x, y) != start:
                self.document.drag(hit, start, (x, y), original)
                if self.document.data != original:
                    self.reset()
        else:
            self.dragging = None
            self.changed()

    # 読み込み画面

    @property
    def pages(self):
        return max(1, math.ceil(len(self.entries) / (COLUMNS * ROWS)))

    def shown_entries(self):
        first = self.page * COLUMNS * ROWS
        for i, entry in enumerate(self.entries[first:first + COLUMNS * ROWS]):
            yield (8 + i % COLUMNS * 97, 22 + i // COLUMNS * 92, 92, 90), entry

    def update_list(self):
        turn = -pyxel.mouse_wheel
        turn += pyxel.btnp(pyxel.KEY_RIGHT) - pyxel.btnp(pyxel.KEY_LEFT)
        if pyxel.btnp(pyxel.KEY_ESCAPE) or pyxel.btnp(pyxel.KEY_I):
            self.entries = None
            return
        if pyxel.btnp(pyxel.MOUSE_BUTTON_LEFT):
            x, y = pyxel.mouse_x, pyxel.mouse_y
            if self.inside((346, 2, 50, 16), x, y):
                self.entries = None
                return
            turn += self.inside((290, 2, 24, 16), x, y) - self.inside((262, 2, 24, 16), x, y)
            for box, entry in self.shown_entries():
                if self.inside(box, x, y):
                    self.import_entry(entry)
                    return
        if turn:
            self.page = min(max(self.page + (1 if turn > 0 else -1), 0), self.pages - 1)

    def draw_list(self):
        pyxel.cls(COL_PANEL)
        self.text(8, 5, "読み込む問題を選ぶ")
        self.text(190, 5, f"{self.page + 1}/{self.pages}ページ")
        self.button((262, 2, 24, 16), "前")
        self.button((290, 2, 24, 16), "次")
        self.button((346, 2, 50, 16), "閉じる")
        for (x, y, w, h), (label, _, stage) in self.shown_entries():
            scale = 76 / FIELD
            left = x + 8
            over = self.inside((x, y, w, h), pyxel.mouse_x, pyxel.mouse_y)
            pyxel.rect(x, y, w, h, COL_BUTTON if over else COL_PANEL)
            pyxel.rect(left, y + 1, 76, 76, COL_GRASS)
            pyxel.clip(left, y + 1, 76, 76)
            for dog in stage["dogs"]:
                path = [(left + a * scale, y + 1 + b * scale) for a, b in dog["path"]]
                for a, b in zip(path, path[1:]):
                    pyxel.line(*a, *b, COL_DOG)
                pyxel.circb(*path[0], dog["radius"] * scale, COL_DOG)
                pyxel.circ(*path[0], 2, COL_DOG)
            for ax, ay, bx, by in stage["fences"]:
                for shift in (0, 1):
                    pyxel.line(left + ax * scale + shift, y + 1 + ay * scale,
                               left + bx * scale + shift, y + 1 + by * scale, COL_FENCE)
            for line in stage["target"]:
                for a, b in zip(line, line[1:]):
                    pyxel.line(left + a[0] * scale, y + 1 + a[1] * scale,
                               left + b[0] * scale, y + 1 + b[1] * scale, COL_TEXT)
            pyxel.clip()
            self.text(left, y + 78, label)

    # 描画

    @staticmethod
    def inside(box, x, y):
        return box[0] <= x < box[0] + box[2] and box[1] <= y < box[1] + box[3]

    @staticmethod
    def mode_box(i):
        return 246, 6 + i * 22, 70, 18

    def text(self, x, y, text, color=COL_TEXT):
        pyxel.text(x, y, text, color, self.font)

    def button(self, box, label, color=COL_BUTTON, text_color=COL_TEXT):
        x, y, w, h = box
        pyxel.rect(x, y, w, h, color)
        self.text(x + (w - self.font.text_width(label)) // 2, y + (h - 10) // 2, label, text_color)

    def draw(self):
        if self.entries is not None:
            self.draw_list()
            return
        pyxel.cls(COL_PANEL)
        pyxel.clip(0, 0, FIELD, FIELD)
        pyxel.rect(0, 0, FIELD, FIELD, COL_GRASS)
        self.draw_field()
        self.draw_edit()
        pyxel.clip()
        self.draw_tools()

    def draw_edit(self):
        data = self.document.data
        if not self.drawing:
            color = COL_INK if self.stroke_ok else COL_MISS
            for a, b in zip(data["stroke"], data["stroke"][1:]):
                pyxel.line(*a, *b, color)
        if self.new_fence:
            pyxel.line(*self.new_fence, COL_TEXT)
        for a, b in zip(self.pending, self.pending[1:]):
            pyxel.line(*a, *b, COL_TEXT)
        for x, y in self.pending:
            pyxel.circ(x, y, 3, COL_TEXT)
        if self.pending:
            pyxel.line(*self.pending[-1], pyxel.mouse_x, pyxel.mouse_y, COL_DOG)
        if self.mode == "draw":
            return
        for i, dog in enumerate(data["dogs"]):
            chosen = self.selected and self.selected[:2] in (("point", i), ("ring", i), ("path", i))
            color = COL_OK if chosen else COL_TEXT
            for x, y in dog["path"]:
                pyxel.rectb(x - 9, y - 9, 19, 19, color)
            if chosen:
                pyxel.circb(*dog["path"][0], dog["radius"], COL_OK)
        for i, (ax, ay, bx, by) in enumerate(data["fences"]):
            chosen = self.selected and self.selected[:2] in (("end", i), ("fence", i))
            for x, y in ((ax, ay), (bx, by)):
                pyxel.rectb(x - 4, y - 4, 9, 9, COL_OK if chosen else COL_TEXT)

    def draw_tools(self):
        for i, (mode, label, _) in enumerate(MODES):
            on = mode == self.mode
            self.button(self.mode_box(i), label, COL_OK if on else COL_BUTTON, 0 if on else COL_TEXT)
        can = {"元に戻す Z": self.document.position > 0,
               "やり直す Y": self.document.position + 1 < len(self.document.history)}
        for box, label, _, _ in self.actions:
            if label.startswith("再生") and self.playing:
                label = "最後まで"
            if label.startswith("問題作成"):
                self.button(box, label, COL_MISS)
            else:
                self.button(box, label, text_color=COL_TEXT if can.get(label, True) else 13)
        self.draw_report()
        self.text(6, 246, *self.message)
        self.text(6, 265, HINTS[self.mode])
        if self.imported and self.imported.startswith("random "):
            self.text(6, 283, "ランダムな問題をもとに編集中", 13)
        elif self.imported:
            source = self.imported.replace("puzzle ", "問題").replace("stage ", "ステージ")
            self.text(6, 283, f"{source}をもとに編集中(元のデータは変わらない)", 13)

    def draw_report(self):
        x, y = 246, 186
        stroke = self.document.data["stroke"]
        if not stroke:
            return
        length = path_length(stroke)
        self.text(x, y, f"線の長さ {length:.0f}")
        if self.state != RUN:
            return
        self.text(x, y + 14, f"羊の線 {sum(map(path_length, self.flock.groups)):.0f}"
                             f"  群れ {len(self.flock.groups)}")
        if self.report:
            ratio, traced, fragile = self.report
            self.text(x, y + 28, f"インク {round(length * ratio)}({ratio}倍)")
            self.text(x, y + 42, "× なぞるだけで解ける" if traced else "○ なぞるだけでは解けない",
                      COL_BAD if traced else COL_OK)
            self.text(x, y + 56, "△ 3pxのずれで解けない" if fragile else "○ 少しずれても解ける",
                      COL_DOG if fragile else COL_OK)
        elif self.inspection:
            self.text(x, y + 28, "検査中" + "." * (pyxel.frame_count // 15 % 4), 13)


def main():
    parser = argparse.ArgumentParser(description="犬と柵を自由に置いて問題を作る")
    add_generator_arguments(parser)
    parser.add_argument("--out", default=ROOT / "puzzles", help="保存先")
    args = parser.parse_args()
    source, worker, _ = start_generator(parser, args)
    try:
        sandbox = Sandbox(source, args.out)
        pyxel.run(sandbox.update, sandbox.draw)
    finally:
        worker.terminate()


if __name__ == "__main__":
    main()
