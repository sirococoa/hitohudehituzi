"""サンドボックスの編集内容。画面に依存しない部分をまとめる。"""

import copy
import json
import math
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "hitohudehituzi"))

from flock import FIELD, nearest_on_fence, resample  # noqa: E402

EDGE = 10                 # 犬と柵を置ける範囲の、外周からの余白(px)
RADIUS = (20, 100)        # 犬の範囲の下限と上限(px)
SMOOTH_PASSES = 12        # 1回の「なめらか」で均す回数。上げると強くかかる
MIN_FENCE = 10            # これより短い柵は作らない(px)


def clamp(x, y):
    return [round(min(max(v, EDGE), FIELD - EDGE)) for v in (x, y)]


def smooth(stroke):
    """両端を保ったまま、手ぶれや細かい角をならす。"""
    points = resample(stroke, 4)
    for _ in range(SMOOTH_PASSES):
        points = [points[0]] + [
            ((a[0] + 2 * b[0] + c[0]) / 4, (a[1] + 2 * b[1] + c[1]) / 4)
            for a, b, c in zip(points, points[1:], points[2:])
        ] + points[1:][-1:]
    return [[round(x, 1), round(y, 1)] for x, y in points]


class Document:
    """犬、柵、線と、その変更履歴。dataを書き換えたら commit() を呼ぶ。"""

    def __init__(self):
        self.data = {"dogs": [], "fences": [], "stroke": []}
        self.history = [copy.deepcopy(self.data)]
        self.position = 0
        self.tag = None

    def commit(self, tag=None):
        """変更を履歴に残す。同じtagが続く間は、1回の変更としてまとめる。"""
        if self.data == self.history[self.position]:
            return False
        del self.history[self.position + 1:]
        if tag is None or tag != self.tag:
            self.position += 1
            self.history.append(None)
        self.history[self.position] = copy.deepcopy(self.data)
        self.tag = tag
        return True

    def move(self, step):
        """step=-1で元に戻す、1でやり直す。"""
        position = self.position + step
        if not 0 <= position < len(self.history):
            return False
        self.position = position
        self.data = copy.deepcopy(self.history[position])
        self.tag = None
        return True

    def replace(self, stage):
        self.data = {
            "dogs": [{"path": [list(p) for p in d["path"]], "radius": d["radius"]}
                     for d in stage["dogs"]],
            "fences": [list(f) for f in stage["fences"]],
            "stroke": [list(p) for p in stage["answer"]],
        }
        self.commit()

    def pick(self, x, y, points_only=False):
        """(x, y)にあるものを (種類, 番号, 部分) で返す。"""
        for i, dog in enumerate(self.data["dogs"]):
            for k, p in enumerate(dog["path"]):
                if math.dist(p, (x, y)) <= 9:
                    return "point", i, k
        for i, (ax, ay, bx, by) in enumerate(self.data["fences"]):
            for k, p in enumerate(((ax, ay), (bx, by))):
                if math.dist(p, (x, y)) <= 6:
                    return "end", i, k
        if points_only:
            return None
        for i, fence in enumerate(self.data["fences"]):
            if math.dist(nearest_on_fence(fence, x, y), (x, y)) <= 5:
                return "fence", i, None
        for i, dog in enumerate(self.data["dogs"]):
            for a, b in zip(dog["path"], dog["path"][1:]):
                if a != b and math.dist(nearest_on_fence((*a, *b), x, y), (x, y)) <= 4:
                    return "path", i, None
        for i, dog in enumerate(self.data["dogs"]):
            for k in (0, -1):
                if abs(math.dist(dog["path"][k], (x, y)) - dog["radius"]) <= 4:
                    return "ring", i, k
        return None

    def drag(self, hit, start, now, original):
        """hitを、startからnowまで動かす。originalは動かす前のdata。"""
        kind, i, k = hit
        dx, dy = now[0] - start[0], now[1] - start[1]
        if kind == "point":
            p = original["dogs"][i]["path"][k]
            self.data["dogs"][i]["path"][k] = clamp(p[0] + dx, p[1] + dy)
        elif kind == "ring":
            self.set_radius(i, math.dist(original["dogs"][i]["path"][k], now))
        elif kind == "path":
            path = original["dogs"][i]["path"]
            dx, dy = self._limit(path, dx, dy)
            self.data["dogs"][i]["path"] = [[x + dx, y + dy] for x, y in path]
        else:
            fence = original["fences"][i]
            ends = [fence[:2], fence[2:]]
            if kind == "end":
                ends[k] = clamp(ends[k][0] + dx, ends[k][1] + dy)
                if math.dist(*ends) < MIN_FENCE:
                    return
            else:
                dx, dy = self._limit(ends, dx, dy)
                ends = [[x + dx, y + dy] for x, y in ends]
            self.data["fences"][i] = ends[0] + ends[1]

    @staticmethod
    def _limit(points, dx, dy):
        """形を保ったまま、全部の点が範囲に収まる移動量にする。"""
        result = []
        for axis, d in ((0, dx), (1, dy)):
            values = [p[axis] for p in points]
            result.append(round(min(max(d, EDGE - min(values)), FIELD - EDGE - max(values))))
        return result

    def set_radius(self, i, radius):
        self.data["dogs"][i]["radius"] = round(min(max(radius, RADIUS[0]), RADIUS[1]))

    def delete(self, hit):
        kind, i, k = hit
        if kind in ("end", "fence"):
            del self.data["fences"][i]
        elif kind == "point" and k > 0:  # 道の途中の点だけを消す
            del self.data["dogs"][i]["path"][k]
        else:
            del self.data["dogs"][i]


def load_entries():
    """読み込める問題を (見出し, 出どころ, 問題) のリストで返す。新しい問題が先。"""
    entries = []
    for path in sorted((ROOT / "puzzles").glob("*.json"), reverse=True):
        data = json.loads(path.read_text())
        label = f"評価{data['rating']}" if data["rating"] else "自作"
        entries.append((f"{data['id']}番 {label}", f"puzzle {data['id']}", data["stage"]))
    stages = json.loads((ROOT / "hitohudehituzi" / "stages.json").read_text())
    for number, stage in enumerate(stages, 1):
        entries.append((f"ステージ{number}", f"stage {number}", stage))
    return entries
