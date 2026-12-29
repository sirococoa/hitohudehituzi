"""問題作成ツール。ランダムな問題を試遊し、評価を付けて puzzles/ に保存する。

使い方: python tools/maker.py [--dogs 1-3] [--fences 0-2] [--runners 0-1] [--seed 数]

- 解くか、右のボタン(スキップ)を押すと、1〜5の評価欄が出る(5が一番面白い)
- 評価はクリックか、キーボードの1〜5で付ける。付けると保存して次の問題へ進む
- Escで終わる。評価していない問題は保存されない
"""

import argparse
import dataclasses
import datetime
import json
import multiprocessing
import queue
import random
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "hitohudehituzi"))
sys.path.insert(0, str(ROOT / "tools"))

import pyxel  # noqa: E402

from config import FLOCK, JUDGE  # noqa: E402
from flock import FIELD, simulate  # noqa: E402
from generator import Options, make_puzzle, round_points  # noqa: E402
from main import (CLEAR, COL_BUTTON, COL_GRASS, COL_OK, COL_PANEL, HEIGHT, RUN, WIDTH,  # noqa: E402
                  Game)

STAGE_KEYS = ("dogs", "fences", "answer", "ink_ratio", "target", "ink")


def generate_forever(output, seed, options):
    """別プロセスで問題を作りためる。outputが埋まっている間は待つ。

    Pyxelは終了時にPythonの後片付けをしないことがあるので、親が終わったら自分で止まる。
    """
    parent = multiprocessing.parent_process()
    output.cancel_join_thread()
    stage = None
    while parent.is_alive():
        if stage is None:
            stage, _ = make_puzzle(seed, options)
            seed += 1
            continue
        try:
            output.put(stage, timeout=1)
            stage = None
        except queue.Full:
            pass


def next_id(folder):
    return max((int(p.stem) for p in folder.glob("*.json")), default=0) + 1


def save_sheet(game, stroke, path):
    """配置、正解、回答(描いた線と、羊が落ち着いた形)を横に並べた画像を保存する。"""
    sheet = pyxel.Image(FIELD * 3, FIELD)
    target = game.target
    for i in range(3):
        game.wait()
        game.previous = []
        game.target = target if i else []
        if i == 2 and stroke:
            game.stroke = stroke
            game.flock = simulate(stroke, game.stage)
        pyxel.cls(COL_GRASS)
        game.draw_field()
        sheet.blt(FIELD * i, 0, pyxel.screen, 0, 0, FIELD, FIELD)
    sheet.save(str(path), 2)


class Maker(Game):
    def __init__(self, source, folder, options, headless=False):
        self.source = source
        self.folder = Path(folder).resolve()
        self.folder.mkdir(parents=True, exist_ok=True)
        self.options = options
        self.ready = False   # 問題を表示しているか
        self.result = None   # 評価待ちなら "clear" か "skip"
        self.rating = None
        super().__init__(headless=headless)

    def load(self, index):
        """次の問題を待つ。ゲームの読み込み処理の代わりに呼ばれる。"""
        self.ready = False
        self.result = None
        self.rating = None
        self.stages = [{"dogs": [], "fences": [], "target": [], "ink": 1}]
        super().load(0)

    def receive(self):
        try:
            stage = self.source.get_nowait()
        except queue.Empty:
            return
        self.stages = [stage]
        super().load(0)
        self.number = next_id(self.folder)
        self.strokes = []
        self.ready = True
        self.began = time.monotonic()

    def update(self):
        if not self.ready:
            self.receive()
        elif self.result:
            self.timer += 1
            self.rating = self.read_rating()
        else:
            self.play()

    def play(self):
        if pyxel.btnp(pyxel.MOUSE_BUTTON_LEFT):
            x, y = pyxel.mouse_x, pyxel.mouse_y
            if self.next_button.contains(x, y):
                self.finish("skip")
                return
            if self.prev_button.contains(x, y):  # 前の問題には戻れない
                return
        before = self.state
        super().update()
        if before != RUN and self.state == RUN:
            self.strokes.append(round_points(self.stroke))
        if self.state == CLEAR:
            self.finish("clear")

    def finish(self, result):
        self.seconds = round(time.monotonic() - self.began, 1)
        self.result = result
        self.drawing = False

    @staticmethod
    def rating_box(value):
        return 12 + (value - 1) * 45, 278, 36, 32

    def read_rating(self):
        for value in range(1, 6):
            if pyxel.btnp(getattr(pyxel, f"KEY_{value}")):
                return value
            x, y, w, h = self.rating_box(value)
            if (pyxel.btnp(pyxel.MOUSE_BUTTON_LEFT)
                    and x <= pyxel.mouse_x < x + w and y <= pyxel.mouse_y < y + h):
                return value
        return None

    def draw(self):
        if self.rating:
            self.save()
            self.load(0)
        super().draw()
        if not self.ready:  # 生成待ち
            pyxel.rect(0, FIELD, WIDTH, HEIGHT - FIELD, COL_PANEL)
            for i in range(3):
                lit = pyxel.frame_count // 15 % 3 == i
                pyxel.circ(100 + i * 20, 120, 5, COL_OK if lit else COL_BUTTON)

    def draw_panel(self):
        super().draw_panel()
        if self.result:
            pyxel.rect(0, 270, WIDTH, HEIGHT - 270, COL_PANEL)
            for value in range(1, 6):
                x, y, w, h = self.rating_box(value)
                pyxel.rect(x, y, w, h, COL_OK if self.result == "clear" else COL_BUTTON)
                pyxel.rect(x + 3, y + 3, w - 6, h - 6, COL_PANEL)
                self.draw_number(x + 11, y + 8, value)
        elif self.ready:
            pyxel.rect(0, 280, 112, 40, COL_PANEL)
            self.draw_number(14, 290, self.number)

    def save(self):
        """画像は 評価_番号.png、データは 番号.json に保存する。"""
        stage = self.stage
        name = f"{self.number:04d}"
        stroke = self.strokes[-1] if self.strokes else []
        save_sheet(self, stroke, self.folder / f"{self.rating}_{name}.png")
        data = {
            "id": self.number,
            "rating": self.rating,
            "result": self.result,
            "seconds": self.seconds,
            "retries": max(0, len(self.strokes) - 1),
            "created": datetime.datetime.now().astimezone().isoformat(timespec="seconds"),
            "stage": {key: stage[key] for key in STAGE_KEYS},
            "strokes": self.strokes,
            "seed": stage["seed"],
            "kind": stage["kind"],
            "options": dataclasses.asdict(self.options),
            "flock": dataclasses.asdict(FLOCK),
            "judge": dataclasses.asdict(JUDGE),
        }
        (self.folder / f"{name}.json").write_text(json.dumps(data, ensure_ascii=False) + "\n")
        print(f"{name}: 評価{self.rating} {self.result} {self.seconds}秒 "
              f"リトライ{data['retries']}", flush=True)


def number_range(text):
    low, _, high = text.partition("-")
    low, high = int(low), int(high or low)
    if not 0 <= low <= high:
        raise argparse.ArgumentTypeError("例: 1-3")
    return low, high


def add_generator_arguments(parser):
    parser.add_argument("--dogs", type=number_range, default=Options.dogs, help="動かない犬の数 (例: 1-3)")
    parser.add_argument("--fences", type=number_range, default=Options.fences, help="柵の数 (例: 1-2)")
    parser.add_argument("--runners", type=number_range, default=Options.runners, help="動く犬の数 (例: 1)")
    parser.add_argument("--seed", type=int, default=None, help="同じ問題を出したいときに指定する")


def start_generator(parser, args):
    """別プロセスで問題を作り始める。(問題が入るキュー, プロセス, 設定) を返す。"""
    if args.dogs[1] + args.runners[1] == 0:
        parser.error("犬が1匹以上必要です")
    options = Options(dogs=args.dogs, fences=args.fences, runners=args.runners)
    seed = random.randrange(10 ** 9) if args.seed is None else args.seed
    context = multiprocessing.get_context("spawn")
    source = context.Queue(maxsize=3)
    worker = context.Process(target=generate_forever, args=(source, seed, options), daemon=True)
    worker.start()
    return source, worker, options


def main():
    parser = argparse.ArgumentParser(description="問題を試遊して評価し、puzzles/ に保存する")
    add_generator_arguments(parser)
    parser.add_argument("--out", default=ROOT / "puzzles", help="保存先")
    args = parser.parse_args()
    source, worker, options = start_generator(parser, args)
    try:
        maker = Maker(source, args.out, options)
        pyxel.run(maker.update, maker.draw)
    finally:
        worker.terminate()


if __name__ == "__main__":
    main()
