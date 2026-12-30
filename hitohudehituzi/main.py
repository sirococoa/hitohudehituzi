"""ひとふでひつじ"""

import json
import math
from pathlib import Path

import pyxel

import title
from flock import FIELD, Flock, clamp_field, hits_fence, judge, path_length, target_points

HERE = Path(__file__).resolve().parent
WIDTH, HEIGHT = 240, 320
COLKEY = 2
MIN_STROKE = 12  # これより短い線は、押し間違いとして無視する(px)

# 色の用途
COL_INK = 0
COL_MISS = 8       # 足りない部分
COL_FENCE = 4
COL_FENCE_TOP = 15
COL_DOG = 9        # 犬の範囲と道
COL_OK = 10        # 覆えた部分、クリア
COL_PANEL = 1
COL_BUTTON = 5
COL_EMPTY = 0
COL_GRASS = 16
COL_GRASS_DARK = 17
COL_TARGET = 18
EXTRA_COLORS = (0x4F9A4A, 0x3C7F3E, 0x93CC78)

DRAW, RUN, FAIL, CLEAR = range(4)


class Sprite:
    def __init__(self, name, width, height):
        self.image = pyxel.Image.from_image(str(HERE / "assets" / f"{name}.png"))
        self.width = width
        self.height = height

    def draw(self, x, y, flip=1):
        """(x, y)を中心に描く。"""
        pyxel.blt(x - self.width / 2, y - self.height / 2, self.image,
                  0, 0, self.width * flip, self.height, COLKEY)


class Button:
    def __init__(self, sprite, x, y):
        self.sprite, self.x, self.y = sprite, x, y

    def contains(self, x, y):
        return abs(x - self.x) <= 22 and abs(y - self.y) <= 18

    def draw(self, color=COL_BUTTON):
        pyxel.rect(self.x - 20, self.y - 14, 40, 28, color)
        self.sprite.draw(self.x, self.y)


class Game:
    def __init__(self, headless=False, size=(WIDTH, HEIGHT), **options):
        pyxel.init(*size, title="ひとふでひつじ", fps=60, headless=headless, **options)
        for color in EXTRA_COLORS:
            pyxel.colors.append(color)
        pyxel.mouse(True)
        self.sheep_image = Sprite("sheep", 8, 8)
        self.dog_image = Sprite("dog", 16, 16)
        self.brush_image = Sprite("brush", 16, 16)
        self.digits_image = Sprite("digits", 80, 8)
        self.prev_button = Button(Sprite("prev", 16, 16), 90, 298)
        self.retry_button = Button(Sprite("retry", 16, 16), 150, 298)
        self.next_button = Button(Sprite("next", 16, 16), 210, 298)
        self.stages = json.loads((HERE / "stages.json").read_text())
        self.load(0)

    def load(self, index):
        self.index = index % len(self.stages)
        self.stage = self.stages[self.index]
        self.target = target_points(self.stage["target"])
        self.previous = []
        self.stroke = []
        self.wait()

    def wait(self):
        """配置を最初に戻し、描けるようにする。"""
        self.state = DRAW
        self.stroke = []
        self.drawing = False
        self.used = 0.0
        self.flock = Flock([(0, 0)], self.stage["dogs"], self.stage["fences"])
        self.flock.groups = []
        self.cover = []
        self.cuts = []
        self.timer = 0

    def update(self):
        self.timer += 1
        x, y = pyxel.mouse_x, pyxel.mouse_y
        if pyxel.btnp(pyxel.MOUSE_BUTTON_LEFT):
            if self.prev_button.contains(x, y):
                self.load(self.index - 1)
            elif self.next_button.contains(x, y):
                self.load(self.index + 1)
            elif self.retry_button.contains(x, y):
                self.wait()
            elif 0 <= x < FIELD and 0 <= y < FIELD and self.state != CLEAR:
                self.wait()
                self.begin(x, y)
        elif self.drawing:
            if pyxel.btn(pyxel.MOUSE_BUTTON_LEFT):
                self.extend(x, y)
            else:
                self.release()
        if self.state == RUN:
            self.run()

    def begin(self, x, y):
        point = clamp_field(x, y)
        if not hits_fence(self.flock.fences, *point):
            self.drawing = True
            self.stroke = [point]

    def extend(self, x, y):
        """ペン先をマウスへ向けて進める。柵とインク切れで止まる。"""
        goal = clamp_field(x, y)
        while True:
            px, py = self.stroke[-1]
            length = math.dist((px, py), goal)
            step = min(length, 2.0, self.stage["ink"] - self.used)
            if length < 1 or step <= 0:
                return
            point = px + (goal[0] - px) * step / length, py + (goal[1] - py) * step / length
            if hits_fence(self.flock.fences, *point):
                return
            self.stroke.append(point)
            self.used += step

    def release(self):
        self.drawing = False
        if path_length(self.stroke) < MIN_STROKE:
            self.stroke = []
            self.used = 0.0
            return
        self.flock = Flock(self.stroke, self.stage["dogs"], self.stage["fences"])
        self.previous = self.stroke
        self.state = RUN
        self.timer = 0

    def run(self):
        self.flock.update()
        self.cuts = [(x, y, t - 1) for x, y, t in self.cuts if t > 1]
        self.cuts += [(x, y, 20) for x, y in self.flock.cuts]
        if self.flock.done:
            clear, _, self.cover = judge(self.flock.sheep, self.stage["target"])
            self.state = CLEAR if clear else FAIL
            self.timer = 0

    def draw(self):
        pyxel.cls(COL_GRASS)
        self.draw_field()
        self.draw_panel()

    @staticmethod
    def draw_grass(height):
        for y in range(10, height, 24):
            for x in range(8 + y % 7 * 3, WIDTH, 32):
                pyxel.line(x, y, x + 1, y + 2, COL_GRASS_DARK)
                pyxel.line(x + 3, y, x + 2, y + 2, COL_GRASS_DARK)

    def draw_field(self):
        self.draw_grass(FIELD)
        for x, y in self.target:
            pyxel.circ(x, y, 5, COL_TARGET)
        for dog in self.flock.dogs:
            self.draw_range(dog)
        for a, b in zip(self.previous, self.previous[1:]):
            pyxel.line(*a, *b, COL_GRASS_DARK)
        for ax, ay, bx, by in self.flock.fences:
            self.draw_fence(ax, ay, bx, by)
        if self.state == DRAW:
            for x, y in self.stroke:
                pyxel.circ(x, y, 2, COL_INK)
        for x, y in sorted(self.flock.sheep, key=lambda p: p[1]):
            hop = 0
            if self.state == CLEAR:  # 喜んで順に跳ねる
                hop = max(0.0, math.sin((self.timer - x / 4) / 8)) * 4
            elif self.state == RUN and self.timer < 12:
                hop = math.sin(self.timer / 12 * math.pi) * 5
            self.sheep_image.draw(x, y - hop)
        if self.state == FAIL:
            for (x, y), ok in zip(self.target, self.cover):
                pyxel.circ(x, y, 1, COL_OK if ok else COL_MISS)
        for dog in self.flock.dogs:
            self.dog_image.draw(dog.x, dog.y)
        for x, y, t in self.cuts:
            pyxel.circb(x, y, 24 - t, COL_OK)
        pyxel.rectb(0, 0, FIELD, FIELD, COL_FENCE)
        pyxel.rectb(1, 1, FIELD - 2, FIELD - 2, COL_FENCE)

    @staticmethod
    def draw_range(dog):
        if dog.moves:
            for a, b in zip(dog.path, dog.path[1:]):
                count = max(1, int(math.dist(a, b) / 6))
                for i in range(count):
                    t = i / count
                    pyxel.circ(a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t, 1, COL_DOG)
            if not dog.done:  # 終点と、そこでの範囲
                x, y = dog.path[-1]
                pyxel.circb(x, y, 5, COL_DOG)
                for i in range(0, 360, 5):
                    pyxel.pset(x + pyxel.cos(i) * dog.radius, y + pyxel.sin(i) * dog.radius, COL_DOG)
        pyxel.circb(dog.x, dog.y, dog.radius, COL_DOG)

    @staticmethod
    def draw_fence(ax, ay, bx, by):
        length = math.dist((ax, ay), (bx, by))
        for i in range(int(length) + 1):
            pyxel.circ(ax + (bx - ax) * i / length, ay + (by - ay) * i / length, 2, COL_FENCE)
        count = max(1, round(length / 14))
        for i in range(count + 1):
            x, y = ax + (bx - ax) * i / count, ay + (by - ay) * i / count
            pyxel.rect(x - 1, y - 4, 3, 7, COL_FENCE_TOP)

    def draw_panel(self):
        pyxel.rect(0, FIELD, WIDTH, HEIGHT - FIELD, COL_PANEL)
        self.brush_image.draw(18, 260)
        pyxel.rect(32, 256, 196, 8, COL_EMPTY)
        rest = max(0.0, 1 - self.used / self.stage["ink"])
        pyxel.rect(32, 256, 196 * rest, 8, COL_MISS if rest < 0.15 else 7)
        self.draw_number(14, 290, self.index + 1)
        self.prev_button.draw()
        self.retry_button.draw(COL_MISS if self.state == FAIL else COL_BUTTON)
        blink = self.state == CLEAR and self.timer // 20 % 2 == 0
        self.next_button.draw(COL_OK if blink else COL_BUTTON)

    def draw_number(self, x, y, value, scale=2, size=8):
        offset = size * (scale - 1) / 2
        for i, ch in enumerate(str(value)):
            pyxel.blt(x + i * size * scale + offset, y + offset, self.digits_image.image,
                      int(ch) * size, 0, size, size, COLKEY, scale=scale)


class Title:
    """線で「ひつじ」と書き、羊に変える。どこを押してもゲームが始まる。"""

    PAUSE = 20   # 書き終えてから羊に変わるまでのフレーム数
    FADE = 24    # 押してから消えるまでのフレーム数

    def __init__(self, game):
        self.game = game
        self.logo_image = Sprite("title", 56, 14)
        self.start_button = Button(game.next_button.sprite, 134, 240)
        self.timer = 0
        self.fade = 0  # 押してからのフレーム数

    @property
    def done(self):
        return self.fade > self.FADE

    def update(self):
        self.timer += 1
        if self.fade or pyxel.btnp(pyxel.MOUSE_BUTTON_LEFT):
            self.fade += 1

    def draw(self):
        pyxel.dither(1 - self.fade / (self.FADE + 1))  # 後ろに描いたゲームが現れる
        pyxel.rect(0, 0, WIDTH, HEIGHT, COL_GRASS)
        self.game.draw_grass(HEIGHT)
        left, top, right, bottom = title.FRAME
        for fence in ((left, top, left, bottom), (right, top, right, bottom),
                      (left, top, right, top), (left, bottom, right, bottom)):
            self.game.draw_fence(*fence)
        pyxel.blt((WIDTH - 56) / 2, 57, self.logo_image.image, 0, 0, 56, 14, COLKEY, scale=3)
        time = self.timer - title.INK_FRAMES - self.PAUSE
        if time < 0:
            points = title.ink_at(self.timer)
            for x, y in points:
                pyxel.circ(x, y, 2, COL_INK)
            if points and self.timer < title.INK_FRAMES:
                self.game.brush_image.draw(points[-1][0] + 6, points[-1][1] - 6)
        else:
            for x, y in sorted(title.SHEEP, key=lambda p: p[1]):
                if time < 12:  # 羊に変わる瞬間は、ゲームと同じように一斉に跳ねる
                    hop = math.sin(time / 12 * math.pi) * 5
                else:          # その後は、ときどき左から順に跳ねる
                    wave = (time - x / 3) % 180
                    hop = math.sin(wave / 16 * math.pi) * 5 if wave < 16 and time > 60 else 0
                self.game.sheep_image.draw(x, y - hop)
        self.game.dog_image.draw(92, 242 - max(0.0, math.sin(self.timer / 10)) * 3)
        self.start_button.draw(COL_OK if self.timer // 30 % 2 else COL_BUTTON)
        pyxel.rectb(0, 0, WIDTH, HEIGHT, COL_FENCE)
        pyxel.rectb(1, 1, WIDTH - 2, HEIGHT - 2, COL_FENCE)
        pyxel.dither(1)


class App:
    """タイトル画面から始めて、ゲームへ移る。"""

    def __init__(self, headless=False):
        self.game = Game(headless=headless)
        self.title = Title(self.game)

    def update(self):
        if self.title:
            self.title.update()
            if self.title.done:
                self.title = None
        else:
            self.game.update()

    def draw(self):
        if not self.title or self.title.fade:
            self.game.draw()
        if self.title:
            self.title.draw()


if __name__ == "__main__":
    app = App()
    pyxel.run(app.update, app.draw)
