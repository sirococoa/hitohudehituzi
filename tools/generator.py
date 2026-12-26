"""問題をランダムに作り、明らかな外れを除く。同じseedと設定なら同じ問題になる。"""

import dataclasses
import itertools
import math
import random
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "hitohudehituzi"))

from config import JUDGE  # noqa: E402
from flock import (FIELD, covered, crosses, hits_fence, judge, nearest_on_fence,  # noqa: E402
                   path_length, resample, simulate, target_points)


@dataclasses.dataclass
class Options:
    dogs: tuple = (1, 3)          # 動かない犬の数の範囲
    fences: tuple = (0, 2)        # 柵の数の範囲
    runners: tuple = (0, 1)       # 動く犬の数の範囲
    ink_ratios: tuple = (1.2, 1.1, 1.05)  # インクの余裕。なぞって解けない最初の値を使う
    min_moved: float = 0.3        # 正解のうち、元の線から離れた部分の割合の下限
    min_size: float = 60.0        # 正解の縦横どちらかの大きさの下限(px)
    min_piece: float = 20.0       # 切れた群れ1本の長さの下限(px)
    max_pieces: int = 3           # 群れの数の上限
    max_turning: float = 900.0    # 正解の曲がりの合計の上限(度)。下げると単純な形になる


def round_points(points):
    return [[round(x, 1), round(y, 1)] for x, y in points]


def random_point(rng, margin):
    return rng.uniform(margin, FIELD - margin), rng.uniform(margin, FIELD - margin)


def make_layout(rng, options):
    fences = []
    for _ in range(rng.randint(*options.fences)):
        x, y = random_point(rng, 40)
        angle = math.radians(rng.randrange(0, 180, 15))
        half = rng.uniform(20, 55)
        dx, dy = math.cos(angle) * half, math.sin(angle) * half
        fences.append([round(min(max(v, 12), FIELD - 12))
                       for v in (x - dx, y - dy, x + dx, y + dy)])
    paths = []
    for _ in range(rng.randint(*options.dogs)):
        paths.append([random_point(rng, 35)])
    for _ in range(rng.randint(*options.runners)):
        path = [random_point(rng, 30)]
        for _ in range(rng.randint(1, 2)):
            angle = math.radians(rng.randrange(0, 360, 45))
            length = rng.uniform(60, 130)
            path.append((path[-1][0] + math.cos(angle) * length,
                         path[-1][1] + math.sin(angle) * length))
        paths.append(path)
    if not paths or any(not 25 <= v <= FIELD - 25 for path in paths for p in path for v in p):
        return None
    spots = [p for path in paths for p in (path if len(path) == 1 else (path[0], path[-1]))]
    if any(math.dist(a, b) < 30 for a, b in itertools.combinations(spots, 2)):
        return None
    if any(math.dist(p, nearest_on_fence(f, *p)) < 14 for p in spots for f in fences):
        return None
    dogs = [{"path": [[round(x), round(y)] for x, y in path], "radius": rng.randint(38, 72)}
            for path in paths]
    return {"dogs": dogs, "fences": fences}


def spline(points):
    """点を滑らかにつなぐ(Catmull-Rom)。"""
    ends = [points[0], *points, points[-1]]
    result = []
    for a, b, c, d in zip(ends, ends[1:], ends[2:], ends[3:]):
        for k in range(12):
            t = k / 12
            result.append(tuple(
                0.5 * (2 * q + (r - p) * t + (2 * p - 5 * q + 4 * r - s) * t * t
                       + (3 * q - p - 3 * r + s) * t ** 3)
                for p, q, r, s in zip(a, b, c, d)))
    return result + [points[-1]]


def make_stroke(rng):
    """少ない点をつないだ線。ときどき輪や、角のある線にする。"""
    kind = rng.choices(("curve", "corner", "loop"), (6, 2, 1))[0]
    if kind == "loop":
        x, y = random_point(rng, 70)
        rx, ry = rng.uniform(25, 60), rng.uniform(25, 60)
        start = rng.uniform(0, math.tau)
        turn = rng.uniform(0.8, 1.0) * math.tau
        return kind, [(x + rx * math.cos(start + turn * k / 40),
                       y + ry * math.sin(start + turn * k / 40)) for k in range(41)]
    points = [random_point(rng, 20)]
    angle = rng.uniform(0, math.tau)
    limit = 45 if kind == "curve" else 100
    for _ in range(rng.randint(2, 4)):
        length = rng.uniform(40, 90)
        points.append((points[-1][0] + math.cos(angle) * length,
                       points[-1][1] + math.sin(angle) * length))
        angle += math.radians(rng.uniform(-limit, limit))
    return kind, spline(points) if kind == "curve" else points


def turning(points):
    """線の曲がりの合計(度)。"""
    points = resample(points, 8)
    total = 0.0
    for a, b, c in zip(points, points[1:], points[2:]):
        diff = math.atan2(c[1] - b[1], c[0] - b[0]) - math.atan2(b[1] - a[1], b[0] - a[0])
        total += abs(math.remainder(diff, math.tau))
    return math.degrees(total)


def drawable(stroke, fences):
    return not (any(hits_fence(fences, x, y) for x, y in stroke)
                or any(crosses(p, q, f) is not None
                       for p, q in zip(stroke, stroke[1:]) for f in fences))


def solved_by_tracing(stage):
    """正解の線を、インクが足りる範囲でなぞるだけで解けるか。"""
    return any(judge(simulate(stroke, stage).sheep, stage["target"])[0]
               for stroke in trace_strokes(stage))


def trace_strokes(stage):
    """正解の線を、インクが足りる範囲でなぞった線を順に返す。"""
    lines = [[tuple(p) for p in line] for line in stage["target"]]
    routes = list(lines)
    if 1 < len(lines) <= 3:  # 切れた群れを、続けて一筆でなぞる場合
        for order in itertools.permutations(lines):
            for flips in itertools.product((1, -1), repeat=len(lines)):
                parts = [line[::flip] for line, flip in zip(order, flips)]
                # 遠くをつなぐと、犬に押させる本来の解き方になるので数えない
                if all(math.dist(a[-1], b[0]) <= 24 for a, b in zip(parts, parts[1:])):
                    routes.append([p for part in parts for p in part])
    for route in routes:
        route = [route[0]] + [b for a, b in zip(route, route[1:]) if a != b]
        points = resample(route, 2)
        count = int(stage["ink"] / 2)
        starts = range(0, max(1, len(points) - count + 6), 6)
        for start in starts:
            stroke = points[start:start + count]
            if len(stroke) < 6 or not drawable(stroke, stage["fences"]):
                continue
            yield stroke


SHIFTS = ((3, 0), (-3, 0), (0, 3), (0, -3))


def survives_shift(stage, shift):
    """描く位置が少しずれても解けるか。"""
    stroke = [(x + shift[0], y + shift[1]) for x, y in stage["answer"]]
    return (drawable(stroke, stage["fences"])
            and judge(simulate(stroke, stage).sheep, stage["target"])[0])


def inspect_steps(stage, options=None):
    """問題の弱点を少しずつ調べるジェネレーター。画面を止めずに調べるために使う。

    最後に (インクの余裕, なぞって解けるか, ずれに弱いか) を返す。
    """
    ratios = (options or Options()).ink_ratios
    fragile = False
    for shift in SHIFTS:
        fragile = fragile or not survives_shift(stage, shift)
        yield
    length = path_length(stage["answer"])
    for ratio in ratios:
        traced = False
        for stroke in trace_strokes(dict(stage, ink=round(length * ratio))):
            traced = judge(simulate(stroke, stage).sheep, stage["target"])[0]
            yield
            if traced:
                break
        if not traced:
            return ratio, False, fragile
    return ratios[-1], True, fragile


def make_puzzle(seed, options=None):
    """(問題, 除いた理由) を返す。どちらか一方は None。"""
    options = options or Options()
    rng = random.Random(seed)
    stage = make_layout(rng, options)
    if stage is None:
        return None, "配置"
    kind, stroke = make_stroke(rng)
    stroke = round_points(resample(stroke, 5))
    if any(not 8 <= v <= FIELD - 8 for p in stroke for v in p) or not drawable(stroke, stage["fences"]):
        return None, "線が描けない"
    length = path_length(stroke)
    if not 90 <= length <= 300:
        return None, "線の長さ"

    flock = simulate(stroke, stage)
    if flock.timed_out:
        return None, "落ち着かない"
    target = [round_points(g) for g in flock.groups]
    moved = covered(target_points(target), resample(stroke, 3))
    if moved.count(False) < options.min_moved * len(moved):
        return None, "ほとんど動かない"
    xs, ys = zip(*flock.sheep)
    if (max(max(xs) - min(xs), max(ys) - min(ys)) < options.min_size
            or len(target) > options.max_pieces
            or min(path_length(g) for g in target) < options.min_piece
            or sum(turning(g) for g in target) > options.max_turning):
        return None, "小さい・細かい"

    stage.update(answer=stroke, target=target)
    if not all(survives_shift(stage, shift) for shift in SHIFTS):
        return None, "ずれに弱い"
    for ratio in options.ink_ratios:
        stage.update(ink_ratio=ratio, ink=round(length * ratio))
        if not solved_by_tracing(stage):
            stage.update(seed=seed, kind=kind)
            return stage, None
    return None, "なぞって解ける"


if __name__ == "__main__":  # 除いた理由の内訳を見る: python tools/generator.py 試す数
    import collections
    import time

    count = int(sys.argv[1]) if len(sys.argv) > 1 else 1000
    began = time.monotonic()
    results = [make_puzzle(seed) for seed in range(count)]
    reasons = collections.Counter(reason or "採用" for _, reason in results)
    print(f"{count}件 {time.monotonic() - began:.1f}秒 許容ずれ{JUDGE.tolerance}px")
    for reason, number in reasons.most_common():
        print(f"{number:6} {reason}")
