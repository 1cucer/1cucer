"""The room: the field that moves everything together, the dust in it, and the red thread that runs through the page."""
import math
import numpy as np
from draw import smooth

TAU = math.tau
T = 12.  # Every film lasts twelve seconds and ends exactly where it began, so all movement is counted in whole turns.
BEHIND = .79  # A path that is exactly this wide passes behind something, and the thread is darker there.


def turn(a, b, angle):
    """Turns two coordinates around the third one."""
    m = np if isinstance(angle, np.ndarray) else math
    cos, sin = m.cos(angle), m.sin(angle)
    return a * cos + b * sin, b * cos - a * sin


class World:
    """One room. Neighbours feel the same push, so things that belong together move together."""

    def __init__(self, width, height, seed, ghost=None, amp=7.):
        self.width, self.height, self.ghost, self.amp = width, height, ghost, amp
        self.chance = R = np.random.default_rng(seed)  # the same seed always gives the same film
        self.waves = [
            (R.uniform(.004, .013) * math.cos(a), R.uniform(.004, .013) * math.sin(a),
             int(R.integers(1, 3)) * (1 if R.random() < .5 else -1), R.uniform(0, TAU), R.uniform(0, TAU))
            for a in R.uniform(0, TAU, 6)
        ]

    def push(self, x, y, t, lightness=1.):
        """Where things are after the field has moved them. Nothing moves at the seams, so the panels always meet."""
        top, bottom = smooth(y / 90), smooth((self.height - y) / 90)
        reach = top * bottom * self.amp * lightness
        dx = dy = 0
        for kx, ky, turns, p, q in self.waves:
            a = x * kx * TAU / 2 + y * ky * TAU / 2 + TAU * turns * t / T + p
            dx = dx + np.sin(a)
            dy = dy + np.cos(a + q)
        dx, dy = dx * reach * .42, dy * reach * .42
        if self.ghost:  # an unseen hand that wanders through the scene, parts the dust and stirs it
            gx, gy, r, force = self.ghost(t)
            ax, ay = x - gx, y - gy
            far = (ax * ax + ay * ay) / (r * r)
            f = np.exp(-far) * force * np.minimum(1, lightness) * top * bottom
            d = np.sqrt(far) + .08
            dx = dx + f * (ax / r / d * .8 - ay / r / d * .75)
            dy = dy + f * (ay / r / d * .8 + ax / r / d * .75)
        return x + dx, y + dy


def hand(cx, cy, ax, ay, r, force):
    """The way of the unseen hand: a slow figure of eight around a point."""
    return lambda t: (cx + ax * math.sin(TAU * t / T), cy + ay * math.sin(TAU * 2 * t / T + .8), r, force)


class Dust:
    """Quiet particles that fill the room. Each floats on its own small loop; a few pass close to the lens."""

    def __init__(self, world, count, near):
        R = world.chance
        self.world = world
        self.x, self.y = R.uniform(0, world.width, count), R.uniform(0, world.height, count)
        self.reach, self.phase = R.uniform(3, 16, count), R.uniform(0, TAU, (3, count))
        self.turns, self.light = R.integers(1, 3, count), R.random(count) ** 3 * 2.2 + .22
        self.near_x, self.near_y = R.uniform(0, world.width, near), R.uniform(80, world.height - 80, near)
        self.near_r, self.near_light = R.uniform(2, 8, near), R.uniform(.12, .42, near)
        self.near_phase = R.uniform(0, TAU, (2, near))

    def __call__(self, t, out):
        c = TAU * t / T
        p = self.phase
        x = self.x + self.reach * np.sin(c * self.turns + p[0])
        y = self.y + self.reach * np.cos(c + p[1])
        out.add(*self.world.push(x, y, t, 1.6), self.light * (.55 + .45 * np.sin(c * self.turns + p[2])), 1)
        p = self.near_phase
        x, y = self.near_x + 26 * np.sin(c + p[0]), self.near_y + 20 * np.sin(c + p[1])
        out.disc(*self.world.push(x, y, t, 2.4), self.near_r, self.near_light * (.7 + .3 * np.sin(c + p[0] * 2)))


def along(points):
    """How far along the line each point lies, in pixels."""
    return np.r_[0, np.cumsum(np.hypot(*np.diff(points[:, :2], axis=0).T))]


class Path:
    """A line through the picture. Every point has a place and a width: how far the thread spreads there."""

    def __init__(self, points):
        self.points = points
        distance = along(points)
        self.length = distance[-1]
        self.share = distance / distance[-1]
        g = np.gradient(points[:, :2], axis=0)
        self.side = np.stack([-g[:, 1], g[:, 0]], 1) / (np.hypot(g[:, 0], g[:, 1])[:, None] + 1e-9)

    @staticmethod
    def through(*stops):
        """A path through (x, y, width). Its curves leave and arrive upright, so the parts join without a corner."""
        parts = []
        for a, b in zip(stops, stops[1:]):
            u = np.linspace(0, 1, 160, endpoint=False)
            v, middle = 1 - u, (a[1] + b[1]) / 2
            parts.append(np.stack([
                v ** 3 * a[0] + 3 * v * v * u * a[0] + 3 * v * u * u * b[0] + u ** 3 * b[0],
                v ** 3 * a[1] + 3 * v * v * u * middle + 3 * v * u * u * middle + u ** 3 * b[1],
                a[2] + (b[2] - a[2]) * smooth(u),
            ], 1))
        return Path(np.concatenate([*parts, np.array([stops[-1]], float)]))

    @staticmethod
    def softened(points, soft):
        """A path along these points, with its corners rounded over [soft] steps on both sides."""
        distance = along(points)
        u = np.linspace(0, distance[-1], 900)
        points = np.stack([np.interp(u, distance, column) for column in points.T], 1)
        weights = np.hanning(2 * soft + 1)
        weights /= weights.sum()
        for j in (0, 1):
            p = points[:, j]
            # Both ends are continued in a mirror, so that the averaging does not pull them inwards.
            longer = np.r_[2 * p[0] - p[soft:0:-1], p, 2 * p[-1] - p[-2:-soft - 2:-1]]
            points[:, j] = np.convolve(longer, weights, "valid")
        return Path(points)

    def at(self, u):
        """Place, width and sideways direction at this share of the way."""
        return [np.interp(u, self.share, column) for column in (*self.points.T[:3], *self.side.T)]


class Thread:
    """The red thread: particles spiral round one another as they travel, with bright pulses running through."""

    def __init__(self, world, path, density=17, speed=62, fade=(0, 0), light=1., wide=1.):
        R = world.chance
        self.world, self.path, self.fade = world, path, fade
        n = int(path.length * density)
        laps = max(1, round(speed * T / path.length))
        self.start = R.random(n)
        self.laps = np.where(R.random(n) < .3, laps + 1, laps)
        # Most particles keep close to the middle, some stray, and a few fly far out.
        k = R.random(n)
        close, stray, far = (np.abs(R.normal(0, spread, n)) for spread in (3.6, 8.5, 22))
        self.radius = np.where(k < .62, close, np.where(k < .93, stray, far)) * wide
        self.phase, self.twist = R.uniform(0, TAU, n), R.integers(1, 4, n)
        self.light = (R.random(n) ** 2.2 * 1.15 + .16) * light * np.exp(-self.radius / 34)
        self.sparks = R.random(n) < .05

    def __call__(self, t, out):
        self.draw(self.path, t, out)

    def draw(self, path, t, out):
        """Draws the thread along this path."""
        u = (self.start + self.laps * t / T) % 1
        x, y, width, nx, ny = path.at(u)
        a = self.phase + TAU * self.twist * t / T + u * path.length / 70
        aside = self.radius * np.cos(a) * width
        pulse = (u * path.length / 520 - 2 * t / T * max(1, round(path.length / 520))) % 1
        light = self.light * np.where(np.abs(width - BEHIND) < .004, .32, 1) * (.72 + .28 * np.sin(a))
        light = light * (1 + 1.5 * np.exp(-((pulse - .5) / .13) ** 2))
        if self.fade[0]:
            light = light * smooth(u / self.fade[0])
        if self.fade[1]:
            light = light * smooth((1 - u) / self.fade[1])
        x, y = self.world.push(x + nx * aside, y + ny * aside, t, 1 + self.radius / 16)
        out.add(x, y, light, 0)
        out.add(x[self.sparks], y[self.sparks], light[self.sparks] * 2.6, 2)
