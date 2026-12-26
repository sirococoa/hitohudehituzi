"""羊の群れの動きと判定。Pyxelに依存せず、乱数も使わない。"""

import math

from config import FLOCK, JUDGE

FIELD = 240   # 牧場の一辺(px)
MARGIN = 5    # 外周の壁の厚さ(px)


def clamp_field(x, y):
    return (min(max(x, MARGIN), FIELD - MARGIN), min(max(y, MARGIN), FIELD - MARGIN))


def path_length(points):
    return sum(math.dist(a, b) for a, b in zip(points, points[1:]))


def resample(points, step):
    """折れ線を、ほぼ等間隔の点に置き直す。両端は保つ。"""
    total = path_length(points)
    if total == 0:
        return [tuple(points[0])]
    count = max(1, round(total / step))
    result = [tuple(points[0])]
    walked = 0.0
    for a, b in zip(points, points[1:]):
        length = math.dist(a, b)
        while length and len(result) < count and total * len(result) / count <= walked + length:
            t = (total * len(result) / count - walked) / length
            result.append((a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t))
        walked += length
    result.append(tuple(points[-1]))
    return result


def nearest_on_fence(fence, x, y):
    ax, ay, bx, by = fence
    dx, dy = bx - ax, by - ay
    t = ((x - ax) * dx + (y - ay) * dy) / (dx * dx + dy * dy)
    t = min(max(t, 0.0), 1.0)
    return ax + dx * t, ay + dy * t


def hits_fence(fences, x, y):
    return any(math.dist((x, y), nearest_on_fence(f, x, y)) < FLOCK.fence_radius for f in fences)


def crosses(p, q, fence):
    """線分pqが柵の中心線と交わるなら、交わる位置(柵の0〜1)を返す。"""
    ax, ay, bx, by = fence
    rx, ry = q[0] - p[0], q[1] - p[1]
    sx, sy = bx - ax, by - ay
    det = rx * sy - ry * sx
    if abs(det) < 1e-9:
        return None
    t = ((ax - p[0]) * sy - (ay - p[1]) * sx) / det
    u = ((ax - p[0]) * ry - (ay - p[1]) * rx) / det
    return u if 0 <= t <= 1 and 0 <= u <= 1 else None


def near_segment(p, a, b, limit):
    dx, dy = b[0] - a[0], b[1] - a[1]
    size = dx * dx + dy * dy
    t = ((p[0] - a[0]) * dx + (p[1] - a[1]) * dy) / size if size else 0.0
    t = min(max(t, 0.0), 1.0)
    return (p[0] - a[0] - dx * t) ** 2 + (p[1] - a[1] - dy * t) ** 2 <= limit * limit


def follows(groups, others, limit):
    """groupsのすべての点が、othersの線からlimit以内にあるか。"""
    segments = [s for g in others for s in zip(g, g[1:] or g)]
    last = 0  # 隣の点は近くの線分に当たるので、前回の位置から探す
    for group in groups:
        for p in group:
            for k in range(len(segments)):
                index = (last + (k + 1) // 2 * (1 if k % 2 else -1)) % len(segments)
                if near_segment(p, *segments[index], limit):
                    last = index
                    break
            else:
                return False
    return True


class Dog:
    """pathが1点なら動かない犬、2点以上なら道を1回走る犬。"""

    def __init__(self, data):
        self.path = [tuple(p) for p in data["path"]]
        self.radius = data["radius"]
        self.x, self.y = self.path[0]
        self.next = 1

    @property
    def moves(self):
        return len(self.path) > 1

    @property
    def done(self):
        return self.next >= len(self.path)

    def update(self):
        rest = FLOCK.dog_speed
        while rest > 0 and not self.done:
            goal = self.path[self.next]
            length = math.dist((self.x, self.y), goal)
            if length <= rest:
                self.x, self.y = goal
                self.next += 1
                rest -= length
            else:
                self.x += (goal[0] - self.x) * rest / length
                self.y += (goal[1] - self.y) * rest / length
                rest = 0


class Flock:
    """1フレームごとに update() を呼び、done になったら judge() で判定する。"""

    def __init__(self, stroke, dogs, fences):
        self.groups = [resample(stroke, FLOCK.spacing)]
        self.dogs = [Dog(d) for d in dogs]
        self.fences = [tuple(f) for f in fences]
        self.frame = 0
        self.settled = False
        self.snapshot = None  # 形が変わったかを比べるための、少し前の群れ
        self.cuts = []  # このフレームで切れた位置

    @property
    def sheep(self):
        return [p for group in self.groups for p in group]

    @property
    def timed_out(self):
        return self.frame >= FLOCK.time_limit

    @property
    def done(self):
        return self.settled or self.timed_out

    def update(self):
        self.frame += 1
        self.cuts = []
        for dog in self.dogs:
            dog.update()
        groups = []
        for group in self.groups:
            groups.extend(self._cut(self._fill(self._thin(self._move(group)))))
        self.groups = groups
        if self.frame % FLOCK.settle_frames == 0:
            self._check_settled()

    def _check_settled(self):
        # 柵沿いでは形が同じまま羊が流れ続けることがあるので、羊ではなく線の形で比べる
        if not all(d.done for d in self.dogs):
            return
        old, self.snapshot = self.snapshot, self.groups
        limit = FLOCK.settle_shift
        self.settled = (old is not None and len(old) == len(self.groups)
                        and follows(self.groups, old, limit) and follows(old, self.groups, limit))

    def _move(self, group):
        result = []
        last = len(group) - 1
        for i, (x, y) in enumerate(group):
            vx = vy = 0.0
            for dog in self.dogs:
                dx, dy = x - dog.x, y - dog.y
                d = math.hypot(dx, dy)
                if d >= dog.radius:
                    continue
                if d < 0.01:  # 犬の真上では、線と直角の向きへ逃げる
                    a, b = group[max(i - 1, 0)], group[min(i + 1, last)]
                    dx, dy = a[1] - b[1], b[0] - a[0]
                    d = math.hypot(dx, dy)
                    if d < 0.01:
                        dx, dy, d = 0.0, -1.0, 1.0
                    speed = FLOCK.flee_speed
                else:
                    speed = FLOCK.flee_speed * (1 - d / dog.radius)
                vx += dx / d * speed
                vy += dy / d * speed
            for j in (i - 1, i + 1):
                if 0 <= j <= last:
                    dx, dy = group[j][0] - x, group[j][1] - y
                    d = math.hypot(dx, dy)
                    if d > FLOCK.slack:
                        force = FLOCK.pull * (d - FLOCK.slack)
                        vx += dx / d * force
                        vy += dy / d * force
            speed = math.hypot(vx, vy)
            if speed > FLOCK.max_step:
                vx *= FLOCK.max_step / speed
                vy *= FLOCK.max_step / speed
            result.append(self._push_out(x + vx, y + vy, x, y))
        return result

    @staticmethod
    def _thin(group):
        """混み合った羊を間引く。線の形は変わらない。"""
        result = [group[0]]
        for p, following in zip(group[1:], group[2:]):
            if math.dist(result[-1], following) >= FLOCK.slack:
                result.append(p)
        return result + group[1:][-1:]

    def _push_out(self, x, y, old_x, old_y):
        for fence in self.fences:
            cx, cy = nearest_on_fence(fence, x, y)
            d = math.hypot(x - cx, y - cy)
            if d < FLOCK.fence_radius:
                if d < 0.01:  # 柵の中心線上なら、元いた側へ戻す
                    x, y = old_x, old_y
                else:
                    x = cx + (x - cx) / d * FLOCK.fence_radius
                    y = cy + (y - cy) / d * FLOCK.fence_radius
        return clamp_field(x, y)

    def _fill(self, group):
        """伸びた隙間に羊を足す。柵を横切る隙間は、柵の端を回るようにつなぐ。"""
        result = [group[0]]
        room = FLOCK.max_sheep - len(self.sheep)
        for p, q in zip(group, group[1:]):
            middle = None
            for fence in self.fences:
                u = crosses(p, q, fence)
                if u is not None:
                    middle = self._around_tip(fence, u)
            if middle is None and math.dist(p, q) > FLOCK.fill_gap:
                x, y = (p[0] + q[0]) / 2, (p[1] + q[1]) / 2
                middle = self._push_out(x, y, *p)
            if middle and room > 0:
                result.append(middle)
                room -= 1
            result.append(q)
        return result

    @staticmethod
    def _around_tip(fence, u):
        ax, ay, bx, by = fence
        length = math.hypot(bx - ax, by - ay)
        ux, uy = (bx - ax) / length, (by - ay) / length
        r = FLOCK.fence_radius
        if u < 0.5:
            return clamp_field(ax - ux * r, ay - uy * r)
        return clamp_field(bx + ux * r, by + uy * r)

    def _cut(self, group):
        """柵の端に引っかかり、引っ張られて鋭く折れた所で群れを切る。"""
        reach = 3  # 折れ具合を見る範囲(匹)
        limit = math.cos(math.radians(FLOCK.cut_angle))
        best = None
        for i in range(reach, len(group) - reach):
            x, y = group[i]
            for ax, ay, bx, by in self.fences:
                for tx, ty, ox, oy in ((ax, ay, bx, by), (bx, by, ax, ay)):
                    if math.dist((x, y), (tx, ty)) > FLOCK.fence_radius + 2:
                        continue
                    near = group[i - reach:i + reach + 1]
                    if all(math.dist(a, b) <= FLOCK.slack for a, b in zip(near, near[1:])):
                        continue
                    px, py = near[0][0] - x, near[0][1] - y
                    qx, qy = near[-1][0] - x, near[-1][1] - y
                    size = math.hypot(px, py) * math.hypot(qx, qy)
                    if size == 0:
                        continue
                    sharp = (px * qx + py * qy) / size
                    wraps = (px + qx) * (ox - tx) + (py + qy) * (oy - ty) > 0
                    if wraps and sharp > limit and (best is None or sharp > best[0]):
                        best = (sharp, i)
        if best is None:
            return [group]
        i = best[1]
        self.cuts.append(group[i])
        return [group[:i], group[i + 1:]]


def simulate(stroke, stage):
    flock = Flock(stroke, stage["dogs"], stage["fences"])
    while not flock.done:
        flock.update()
    return flock


def target_points(target):
    return [p for line in target for p in resample(line, 3)]


def covered(points, others):
    """pointsの各点について、近くにothersがあるかを返す。"""
    limit = JUDGE.tolerance ** 2
    return [any((x - a) ** 2 + (y - b) ** 2 <= limit for a, b in others) for x, y in points]


def judge(sheep, target):
    """(クリアか, 正解の点, 各点を覆えたか) を返す。"""
    points = target_points(target)
    cover = covered(points, sheep)
    inside = covered(sheep, points)
    clear = (sum(cover) >= JUDGE.cover * len(cover)
             and sum(inside) >= JUDGE.inside * len(inside))
    return clear, points, cover
