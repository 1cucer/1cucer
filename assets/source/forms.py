"""What stands in the rooms. Every form is made of particles.

They all work the same way: __init__ gives every particle its place, weight and path once, with the chance of the room,
and __call__(t, out) draws them at second t. The order of the random numbers decides how a film looks.
"""
import math
import numpy as np
from draw import smooth
from field import TAU, T, Path, Thread, turn
from round import ROUND


# ---------- solids: each function returns n points in space, about one unit from the centre ----------
def along_edges(edges, n, R, thickness):
    """Points on straight edges. Longer edges get more, so that all look equally bright."""
    start, end = (np.array([edge[i] for edge in edges], float) for i in (0, 1))
    length = np.linalg.norm(start - end, axis=1)
    i, u = R.choice(len(edges), n, p=length / length.sum()), R.random(n)[:, None]
    return start[i] + (end[i] - start[i]) * u + R.normal(0, 1, (n, 3)) * (thickness * R.random(n) ** 1.5 * 2)[:, None]


def monument(R, n):
    """Five square steps, each smaller than the one below. Half of the points draw the edges, the rest fill the faces."""
    step = np.minimum(4, (R.random(n) ** 1.35 * 5).astype(int))
    half, floor, tall = .95 - step * .195, -.78 + step * .31, .31
    side, u, kind = R.integers(0, 4, n), R.uniform(-1, 1, n) * half, R.random(n)
    up = np.where(kind < .5, np.where(R.random(n) < .55, tall, 0), R.random(n) * tall)
    top = kind > .82
    out = np.where(top, half - R.random(n) * .195, half)
    up = np.where(top, tall, up)
    u = np.where((kind > .5) & (kind < .62), np.sign(u) * half, u)
    facing = np.array([[0, 1], [0, -1], [1, 0], [-1, 0]])[side]
    points = np.stack([np.where(side < 2, u, facing[:, 0] * out), floor + up, np.where(side < 2, facing[:, 1] * out, u)], 1)
    return points + R.normal(0, .006, (n, 3))


def gem(R, n):
    """A cut stone with eight sides: six of ten points draw its edges, the others fill its faces."""
    def corner(i, radius, height, shift):
        """Corner i of eight on a ring."""
        a = (i + shift) / 8 * TAU
        return math.cos(a) * radius, height, math.sin(a) * radius

    edges, faces = [], []
    for i in range(8):
        a, b = corner(i, .56, .5, 0), corner(i + 1, .56, .5, 0)
        c, d = corner(i, 1, .14, .5), corner(i + 1, 1, .14, .5)
        tip = (0, -.95, 0)
        edges += [(a, b), (c, d), (a, c), (b, c), (c, tip)]
        faces += [(a, b, c), (b, c, d), (c, d, tip), (a, b, (0, .5, 0))]
    lines = int(n * .6)
    points = along_edges(edges, lines, R, .009)
    face = np.array(faces)[R.integers(0, len(faces), n - lines)]
    # Two sorted random numbers spread points evenly over a triangle.
    p, q = np.sort(R.random((2, n - lines)), 0)[:, :, None]
    return np.concatenate([points, face[:, 0] * p + face[:, 1] * (q - p) + face[:, 2] * (1 - q)])


def sphere(R, n):
    """Points spread evenly over a ball."""
    a, u = R.uniform(0, TAU, n), R.uniform(-1, 1, n)
    q = np.sqrt(1 - u * u)
    return np.stack([np.cos(a) * q, u, np.sin(a) * q], 1)


class Cloud:
    """A solid made of particles. It turns, its skin breathes, and some particles leave the surface and come home."""

    def __init__(self, world, points, cx, cy, size, pitch, sym, light):
        R = world.chance
        self.world, self.sym = world, sym
        self.cx, self.cy, self.size, self.pitch, self.spin = cx, cy, size, pitch, TAU / sym
        # The solid looks the same after 1/sym of a turn. One part is worked out and drawn sym times.
        self.points = points[:len(points) // sym]
        n = len(self.points)
        self.phase, self.breath = R.uniform(0, TAU, (4, n)), .006 + R.random(n) ** 4 * .05
        self.light = (R.random(n) ** 2 * 1.0 + .14) * light
        self.leaves, self.away = R.random(n) < .12, R.uniform(.1, .55, n)
        self.turns, self.sparks = R.integers(1, 4, n), R.random(n) < .03

    def __call__(self, t, out):
        c, p = TAU * t / T, self.phase
        gone = np.where(self.leaves, self.away * (.5 - .5 * np.cos(c + p[3])), 0)
        x = self.points[:, 0] * (1 + gone) + self.breath * np.sin(c * self.turns + p[0])
        y = self.points[:, 1] * (1 + gone * .6) + self.breath * np.cos(c * self.turns + p[1]) + gone * .12
        z = self.points[:, 2] * (1 + gone) + self.breath * np.sin(c * self.turns + p[2])
        part = np.repeat(np.arange(self.sym), len(self.points)) * TAU / self.sym
        x, y, z, gone, light, sparks = (np.tile(v, self.sym) for v in (x, y, z, gone, self.light, self.sparks))
        x, z = turn(x, z, .35 + self.spin * t / T + gone * 1.1 + part)
        z, y = turn(z, y, self.pitch + .05 * math.sin(c))
        k = 3.6 / (3.6 - z)  # what is nearer looks larger
        x, y = self.cx + x * k * self.size, self.cy - y * k * self.size + 6 * math.sin(c)
        light = light * np.clip(.62 + .5 * z, .14, 1.5) * (1 - .75 * np.minimum(1, gone * 2.4))
        x, y = self.world.push(x, y, t, .55)
        out.add(x, y, light, 0)
        out.add(x[sparks], y[sparks], light[sparks] * 2.4, 2)


class Hole:
    """A black hole. Inner particles fly, outer ones drift; the side that comes towards us burns brighter."""
    TILT, ROLL, EDGE = .2, -.16, .79

    def __init__(self, world, cx, cy, size, n=50000):
        R = world.chance
        self.world, self.cx, self.cy, self.size = world, cx, cy, size
        # The disc.
        self.q = q = self.EDGE + R.random(n) ** 1.9 * 1.25
        self.angle = R.uniform(0, TAU, n)
        self.turns = np.maximum(1, np.round(4.2 / q ** 1.5 + R.uniform(-.5, .5, n)))
        self.height = R.normal(0, 1, n) * (.012 + .05 * (q - self.EDGE) ** 1.6)
        self.light = (R.random(n) ** 2 * 1.5 + .16) * np.exp(-(q - self.EDGE) * 1.15)
        self.sparks = R.uniform(0, TAU, n) < .16
        # The ring of light bent around the hole, and above it the part of the disc that is hidden behind.
        n = int(n * .42)
        anywhere = R.uniform(0, TAU, n)
        self.bent = bent = R.random(n) < .55
        self.ring_q = np.where(bent, .63 + R.random(n) ** 2.4 * .5, .612 + np.abs(R.normal(0, .008, n)))
        self.ring_angle = np.where(bent, -TAU / 4 + R.normal(0, .85, n), anywhere)
        self.ring_turns = R.integers(1, 3, n)
        R.random(n)  # Not used. Without this draw every later number, and with it the film, would be another one.
        self.ring_light = (R.random(n) ** 2 + .12) * np.where(bent, np.exp(-(self.ring_q - .63) * 4.2) * 1.5, 1.5)
        self.ring_phase = R.uniform(0, TAU, n)

    def place(self, x, y):
        """From the plane of the hole to the picture."""
        y, x = turn(y, x, self.ROLL)
        return self.cx + self.size * x, self.cy + self.size * y

    def __call__(self, t, out):
        c = TAU * t / T
        a = self.angle + c * self.turns
        q = self.q * (1 + .03 * np.sin(3 * self.angle + c * 2 + self.q * 5) * .5)
        x, z = np.cos(a) * q, np.sin(a) * q
        y = z * math.sin(self.TILT) + (self.height + .02 * np.sin(2 * a - c * 2) * (self.q - self.EDGE))
        hidden = (z < 0) & (x * x + y * y < .605 ** 2)
        arms = .62 + .55 * np.cos(2 * (a - c * 2) + np.log(self.q) * 7) ** 2
        light = self.light * arms * (1.05 - .55 * np.cos(a + .5)) * np.where(hidden, 0, 1)
        x, y = self.world.push(*self.place(x, y), t, .35 + self.q * .5)
        out.add(x, y, light, 0)
        out.add(x[self.sparks], y[self.sparks], light[self.sparks] * 2.2, 2)

        # The bent light only sways. The ring itself runs around.
        sway = c * self.ring_turns + self.ring_phase
        a = np.where(self.bent, self.ring_angle + .16 * np.sin(sway), self.ring_angle + c * self.ring_turns)
        q = self.ring_q * (1 + np.where(self.bent, .05 * np.sin(sway + self.ring_phase), 0))
        x, y = self.world.push(*self.place(np.cos(a) * q, np.sin(a) * q), t, np.where(self.bent, .7, .22))
        out.add(x, y, self.ring_light * (.8 + .35 * np.cos(a - 2.6)), 0)


class Water:
    """Drops fall from the thread; each ring that leaves carries every particle it meets."""

    def __init__(self, world, cx, cy, size, n=26000):
        R = world.chance
        self.world, self.cx, self.cy, self.size = world, cx, cy, size
        self.q, self.angle = np.sqrt(R.random(n)) * 1.5, R.uniform(0, TAU, n)
        self.light, self.phase, self.turns = R.random(n) ** 2 + .08, R.uniform(0, TAU, (2, n)), R.integers(1, 3, n)

    def __call__(self, t, out):
        c, high = TAU * t / T, 0
        for drop in range(4):
            age = ((t / T * 4 - drop) % 4) * T / 4
            front = self.q - age * .21
            high = high + np.exp(-(front / .10) ** 2) * np.exp(-age * .30) * np.cos(front * 46) * smooth(age / .25)
        r = self.q + .012 * np.sin(c * self.turns + self.phase[0]) + high * .014
        x = self.cx + np.cos(self.angle) * r * self.size
        y = self.cy + np.sin(self.angle) * r * .34 * self.size - high * self.size * .13
        shine = .34 + 1.9 * np.maximum(0, high) + .10 * np.sin(c * self.turns + self.phase[1])
        light = self.light * np.exp(-self.q * 1.15) * shine * (1 + .35 * np.sin(self.angle))
        out.add(*self.world.push(x, y, t, .45), np.maximum(0, light) * 17, 0)


# ---------- Red Blocks ----------
class Board:
    """A real round of the game. Two finished blocks of four rows turn to dust and run into the thread."""
    TONE = {"I": 1, "O": .55, "T": .82, "S": .42, "Z": .68, "L": .92, "J": .34}
    BEAT, FALL = .535, .34  # seconds between two pieces, and how long one falls
    GRAINS = 46  # pieces of dust in one cell

    def __init__(self, world, cx, floor, cell, rows):
        R = world.chance
        self.world, self.cx, self.floor, self.cell, self.rows = world, cx, floor, cell, rows
        self.hits = [i * self.BEAT + self.FALL for i in range(len(ROUND))]
        # An upright I in the last column finishes four rows.
        self.clears = [i * self.BEAT + .62 for i, (_, cells) in enumerate(ROUND) if {x for x, _ in cells} == {9}]
        self.cells = [(i, kind, x, y) for i, (kind, cells) in enumerate(ROUND) for x, y in cells]
        size = len(self.cells), self.GRAINS
        self.fling, self.spot = R.normal(0, 1, (*size, 2)), R.random((*size, 2))
        self.lag, self.light = R.random(size), R.random(size) ** 1.5 + .2

    def shake(self, t):
        """The floor trembles a little whenever a piece lands."""
        return sum(math.exp(-z * 7) * math.sin(z * 34) * 3.2 for z in ((t - hit) % T for hit in self.hits))

    def __call__(self, t, out):
        c, first = self.cell, self.clears[0]
        floor = self.floor + self.shake(t) * .5
        dust = []
        for n, (i, kind, x, y) in enumerate(self.cells):
            start, end = i * self.BEAT, self.clears[0 if y < 4 else 1]
            # The upper four rows come down when the lower four are gone. Later pieces land there at once.
            upper, later, sunk = y >= 4, start > first, t > first + .16
            left = self.cx + (x - 5) * c
            if start <= t < end:
                top = floor - ((y - 4 if later or upper and sunk else y) + 1) * c
                if upper and sunk and not later:
                    top -= 4 * c * (1 - smooth((t - first - .16) / .22))
                self.block(out, i, kind, left, top, (t - start) / self.FALL, end - t, later)
            elif (age := (t - end) % T) < 2.6:
                dust.append(self.dust(n, kind, x, left, self.floor - ((y - 4 if upper else y) + 1) * c, age))
        if dust:
            x, y, light = (np.concatenate(part) for part in zip(*dust))
            x, y = self.world.push(x, y, t, .8)
            out.add(x, y, light * 1.5, 0)
            out.add(x[::9], y[::9], light[::9] * 3, 2)

    def block(self, out, i, kind, left, top, fallen, remaining, later):
        """One cell of a piece. It drifts across, drops with weight, and lights up just before it goes."""
        c = self.cell
        if fallen < 1:
            cells = ROUND[i][1]
            left += (4.5 - np.mean([x for x, _ in cells])) * c * (1 - smooth(fallen / .55))
            height = self.rows - 1 - max(y for _, y in cells) + (4 if later else 0)
            top -= height * c * (1 - max(0, (fallen - .35) / .65) ** 2.2)
            if fallen > .45:  # the trail of the fall
                out.rect(left + 5, top - c * 2.2 * (fallen - .4), c - 10, c * 2.4 * (fallen - .4), .10, 4)
        flash = 1 + .5 * max(0, 1 - remaining / .14)
        out.rect(left + 1.6, top + 1.6, c - 3.2, c - 3.2, min(1, self.TONE[kind] * flash), 4)

    def dust(self, n, kind, column, left, top, age):
        """What a finished cell becomes: it bursts, falls, and is drawn into the thread. Returns places and light."""
        c, spot, fling, lag = self.cell, self.spot[n], self.fling[n], self.lag[n]
        d = np.maximum(0, age - abs(column - 4.5) * .035 - lag * .12)  # the middle goes first
        burst = 1 - np.exp(-d * 3)
        x = left + spot[:, 0] * c + fling[:, 0] * 34 * burst
        y = top + spot[:, 1] * c + (fling[:, 1] * 30 - 46) * burst + d * d * 42
        pull = smooth((d - .35 - lag * .5) / 1.35)
        x = x + (self.cx - x) * pull ** 1.4
        y = np.minimum(y, self.floor - 3) * (1 - pull) + (self.floor + 16) * pull
        return x, y, self.light[n] * (.55 + .6 * self.TONE[kind]) * (1 - smooth((d - 1.7) / .6))


class Arch(Thread):
    """A doorway drawn by the thread; when something lands inside, the ring of it runs along the stone."""

    def __init__(self, world, path, board, **look):
        super().__init__(world, path, **look)
        self.board = board

    def __call__(self, t, out):
        path = self.path
        way = (1 - path.share) * path.length
        ring = sum(
            np.exp(-z * 3.2) * np.sin((way - z * 620) / 34) * np.exp(-((way - z * 620) / 120) ** 2)
            for z in ((t - hit) % T for hit in self.board.hits)
        )
        points = path.points.copy()
        points[:, :2] += path.side * (ring * 9)[:, None]
        moved = Path(points)
        moved.share = path.share  # the particles keep their places while the stone trembles
        self.draw(moved, t, out)


# ---------- the screens ----------
def frame(R, n, x, y, w, h, r):
    """Points on the outline of a rectangle with round corners, evenly spread along its eight parts."""
    r = min(r, w / 2, h / 2)
    a, b, q = w - 2 * r, h - 2 * r, TAU * r / 4
    sin, cos = lambda d: np.sin(d / r) * r, lambda d: np.cos(d / r) * r
    parts = [
        (a, lambda d: (x + r + d, 0 * d + y)),
        (q, lambda d: (x + w - r + sin(d), y - r + cos(d))),
        (b, lambda d: (0 * d + x + w, y - r - d)),
        (q, lambda d: (x + w - r + cos(d), y - h + r - sin(d))),
        (a, lambda d: (x + w - r - d, 0 * d + y - h)),
        (q, lambda d: (x + r - sin(d), y - h + r - cos(d))),
        (b, lambda d: (0 * d + x, y - h + r + d)),
        (q, lambda d: (x + r - cos(d), y - r + sin(d))),
    ]
    way = R.random(n) * (2 * a + 2 * b + 4 * q)
    X, Y, start = np.zeros(n), np.zeros(n), 0
    for length, place in parts:
        here = (way >= start) & (way < start + length)
        X[here], Y[here] = place(way[here] - start)
        start += length
    return X, Y


def page(size, x, y, tall=1):
    """What a screen shows, as boxes (x, y, width, height, weight): a title, two lines, a chart and two cards."""
    boxes = [(0, 0, .62, .085, 1.5), (0, .14, .9, .034, .8), (0, .205, .7, .034, .6), (0, .3, 1, .42, .0),
             (0, .79, .47, .24, 1.0), (.53, .79, .47, .24, .45)]
    return [(x + a * size, y - b * tall, w * size, h * tall, weight) for a, b, w, h, weight in boxes]


CHART = 3  # the place of the chart in a page
# The outline with its corner, the camera, and the page of each device: two phones and a computer.
SCREENS = [
    ((-.39, .82, .78, 1.64, .10), (-.03, .76, .06, .06), page(.6, -.3, .6)),
    ((-.38, .82, .76, 1.64, .18), (-.12, .76, .24, .065), page(.58, -.29, .58)),
    ((-1.1, .72, 2.2, 1.44, .07), (-1.0, .655, .14, .05), page(1.5, -.75, .42, .92)),
]


class Device:
    """One app on every screen: the same particles form two phones and a computer, one after the other."""

    def __init__(self, world, cx, cy, size, n):
        R = world.chance
        self.world, self.cx, self.cy, self.size = world, cx, cy, size
        light, kind, pick = R.random(n) ** 2 + .12, R.random(n), R.random(n)
        rim, shown = kind < .34, kind > .5  # the front edge, and what is on the screen; the others are the body
        self.shapes = []
        for (fx, fy, fw, fh, corner), camera, boxes in SCREENS:
            x, y = frame(R, n, fx, fy, fw, fh, corner)
            z = np.where(rim, R.normal(0, .006, n), -R.random(n) ** 1.6 * .16)
            wider = 1 + np.where(rim, 0, R.random(n) ** 3 * .05)
            # Larger and heavier boxes get more particles.
            weight = np.array([w * h * max(heavy, .16) for _, _, w, h, heavy in boxes] + [camera[2] * camera[3] * 1.6])
            box = np.searchsorted(np.cumsum(weight) / weight.sum(), pick)
            bx, by, bw, bh = np.array([b[:4] for b in boxes] + [camera])[np.minimum(box, len(weight) - 1)].T
            x = np.where(shown, bx + R.random(n) * bw, x * wider)
            y = np.where(shown, by - R.random(n) * bh, y * wider)
            z = np.where(shown, .02, z)
            # The chart is a curve with a soft filling below it.
            chart, u = (box == CHART) & shown, R.random(n)
            R.random(n)  # Not used. Without this draw every later number, and with it the film, would be another one.
            curve, fill = .5 + .26 * np.sin(u * 7 + fw) + .16 * np.sin(u * 17 + 1), R.random(n)
            x = np.where(chart, bx + u * bw, x)
            y = np.where(chart, by - bh + bh * np.where(fill < .45, curve, curve * fill), y)
            self.shapes.append(np.stack([x, y, z], 1))
        self.lag, self.phase, self.arc = R.random(n), R.uniform(0, TAU, (3, n)), R.normal(0, 1, (n, 3))
        self.turns, self.sparks = R.integers(1, 4, n), R.random(n) < .02
        self.light = light * np.where(shown, 1.0, 1.15)

    def __call__(self, t, out):
        c, q = TAU * t / T, t / T * 3
        now, after = self.shapes[int(q) % 3], self.shapes[(int(q) + 1) % 3]
        # Each device rests, then its particles fly in an arc to their places in the next one, some a little later.
        f = smooth((q % 1 - .60 - self.lag * .17) / .23)
        points, flight = now + (after - now) * f[:, None], np.sin(math.pi * f)[:, None]
        points = points + self.arc * flight * np.array([.10, .13, .22]) \
            + np.stack([-points[:, 1], points[:, 0], 0 * f], 1) * flight * .35
        x, y, z = (points + .006 * np.sin(c * self.turns + self.phase).T).T
        x, z = turn(x, z, .40 * math.sin(c + .6))
        y = y * math.cos(.06) - z * math.sin(.06)
        k = 4 / (4 - z)
        x, y = self.cx + x * k * self.size, self.cy - y * k * self.size + 5 * math.sin(c * 2)
        light = self.light * np.clip(.85 + .5 * z, .3, 1.4)
        x, y = self.world.push(x, y, t, .32)
        out.add(x, y, light * .95, 0)
        out.add(x[self.sparks], y[self.sparks], light[self.sparks] * 2, 2)


# ---------- the door ----------
class Horizon:
    """The edge of a world, with air above it."""

    def __init__(self, world, cx, top, radius, n=60000):
        R = world.chance
        self.world, self.cx, self.top, self.radius = world, cx, top, radius
        self.x, k = R.uniform(-60, world.width + 60, n), R.random(n)
        ground, low, air = np.abs(R.normal(0, 1.6, n)), R.exponential(16, n), R.exponential(62, n)
        self.height = h = np.where(k < .42, ground, np.where(k < .8, low, air))
        self.light = (R.random(n) ** 2 + .1) * np.where(k < .42, 1.1, np.exp(-h / 75) * .75)
        self.phase, self.turns = R.uniform(0, TAU, (2, n)), R.integers(1, 3, n)

    def __call__(self, t, out):
        c = TAU * t / T
        x = self.x + 18 * np.sin(c * self.turns + self.phase[0])
        ground = self.top + self.radius - np.sqrt(np.maximum(0, self.radius ** 2 - (x - self.cx) ** 2))
        drift = 1 + .25 * np.sin(c * self.turns + self.phase[1]) + .25 * np.sin(x * .012 + c * 2)
        y = ground - self.height * drift
        px, py = self.world.push(x, y, t, np.minimum(2, self.height / 20))
        out.add(px, np.where(self.height < 4, y, py), self.light, 0)


class Sun:
    """A burning ball, seen only through the door."""

    def __init__(self, world, cx, cy, radius, door, n=52000):
        R = world.chance
        self.world, self.cx, self.cy, self.radius, self.door = world, cx, cy, radius, door
        # Most particles are on the surface, and one of five is somewhere in the glow around it.
        self.points = sphere(R, n) * np.where(R.random(n) < .8, 1, 1 + R.random(n) ** 2.5 * .5)[:, None]
        self.light = R.random(n) ** 1.6 + .2
        # Not used. Without these draws every later number, and with it the film, would be another one.
        R.uniform(0, TAU, (2, n)), R.integers(1, 3, n)

    def __call__(self, t, out):
        c, r = TAU * t / T, self.radius
        x, z = turn(self.points[:, 0], self.points[:, 2], c)
        y = self.points[:, 1]
        boil = 1 + .008 * np.sin(5 * x + c * 2) * np.cos(4 * y - c)
        spots = .75 + .35 * np.sin(7 * x + 3 * y + c * 2) * np.sin(6 * y - c)
        light = self.light * spots * np.where(z > -.2, 1, .35)
        x, y = self.cx + x * r * boil, self.cy - y * r * boil + 10 * math.sin(c)
        middle, half, arch, floor = self.door
        seen = (np.abs(x - middle) < half) & (y < floor) & (y > arch - half)
        x, y = self.world.push(x, y, t, .3)
        out.add(x[seen], y[seen], light[seen] * 1.5, 0)


class Beam:
    """What the open door lets out onto the ground."""

    def __init__(self, world, cx, top, half, bottom, n=17000):
        R = world.chance
        self.cx, self.top, self.half, self.bottom = cx, top, half, bottom
        self.start, self.side, self.light = R.random(n), R.uniform(-1, 1, n), R.random(n) ** 2 + .1
        self.turns, self.phase = R.integers(1, 3, n), R.uniform(0, TAU, n)

    def __call__(self, t, out):
        c, u = TAU * t / T, (self.start + self.turns * t / T) % 1
        x = self.cx + self.side * (self.half + u * 150) + u * 60 * np.sin(c + self.phase) * .2
        y = self.top + (self.bottom - self.top) * u ** 1.25
        out.add(x, y, self.light * (1 - u) ** 1.7 * (.75 + .4 * np.sin(c * 2 + self.side * 9)) * 3.4, 0)


# ---------- the line of time ----------
def clock(t):
    """Time rests at every company, then moves on to the next. Returns its place (0 to 5) and its strength."""
    t = (t + .9) % T
    if t < .9:
        return smooth(t / .9 * .5 + .5) * 2 - 1, smooth(t / .6)
    at = .9
    for i in range(1, 5):
        if t < at + 1.8:
            return float(i), 1.
        at += 1.8
        way = 1. if i < 4 else .9
        if t < at + way:
            q = (t - at) / way
            return (i + smooth(q), 1.) if i < 4 else (4 + smooth(q * .5) * 2, smooth((1 - q) / .6))
        at += way
    return 5., 0.


def moment(q, width):
    """Where a place in time is in the picture. The four companies stand in the middle of four equal parts."""
    return width * (q - .5) / 4


class Ruler:
    """The line of time: marks that rise as the present passes under them."""

    def __init__(self, world, first, count, step):
        self.width, self.marks = world.width, [first + i * step for i in range(count)]
        self.sway = world.chance.uniform(.8, 1.2, count)

    def __call__(self, t, out):
        q, strength = clock(t)
        now = moment(q, self.width)
        for i, x in enumerate(self.marks):
            near = math.exp(-((x - now) / (self.width * .034)) ** 2) * strength
            height = 11 + 44 * near + 1.6 * math.sin(TAU * t / T * 2 + i * .35) * self.sway[i]
            out.rect(x - 1, 0, 2, height, .42 + .58 * near, 1)
        out.rect(now - 1.7, 0, 3.4, 66 * strength + .01, strength, 1.5)
