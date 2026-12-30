"""タイトル画面の文字の形。一筆で書いた線が、羊の列に変わる。"""

from flock import FLOCK, path_length, resample

SIZE = 64          # 文字の枠の一辺(px)
INK_SPEED = 3.0    # 線を書く速さ(px/フレーム)
FRAME = (8, 34, 232, 178)  # 文字を囲む柵の、左、上、右、下

# 「ひつじ」の、文字の左上の位置と、線が通る点(枠の中の座標)
LETTERS = (
    ((18, 104), [[(3, 14), (14, 14), (25, 10), (14, 26), (9, 42), (17, 56), (31, 57), (42, 45),
                  (45, 28), (43, 11), (50, 24), (61, 34)]]),
    ((92, 104), [[(2, 24), (18, 16), (38, 12), (55, 20), (58, 36), (46, 50), (24, 57)]]),
    ((166, 104), [[(16, 6), (14, 26), (15, 45), (25, 57), (40, 54), (52, 42)],
                  [(33, 10), (38, 22)], [(47, 5), (52, 17)]]),
)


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


STROKES = [spline([(left + x, top + y) for x, y in points])
           for (left, top), strokes in LETTERS for points in strokes]
INK = [resample(stroke, 2) for stroke in STROKES]
SHEEP = [p for stroke in STROKES for p in resample(stroke, FLOCK.spacing)]
INK_FRAMES = int(sum(map(path_length, STROKES)) / INK_SPEED)


def ink_at(frame):
    """frameまでに書けた線の点。"""
    points = [p for stroke in INK for p in stroke]
    return points[:int(len(points) * min(1, frame / INK_FRAMES))]
