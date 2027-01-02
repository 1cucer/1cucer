"""Paper and ink: soft dots, blocks, glow and lettering. Everything here is one colour, from 0 (dark) to 1 (bright)."""
import functools, math, pathlib
import numpy as np
from numba import njit
from PIL import Image, ImageDraw, ImageFont

LETTERS = str(pathlib.Path(__file__).with_name("RHD.ttf"))


# The next three functions touch every particle or every pixel, so numba turns them into machine code.
@njit(fastmath=True, cache=True)
def splat(picture, x, y, light):
    """Adds tiny dots. Each one shares its light between the four pixels around it, so it can move by less than a pixel."""
    height, width = picture.shape
    for i in range(x.size):
        fx, fy = x[i] - .5, y[i] - .5
        ix, iy = int(math.floor(fx)), int(math.floor(fy))
        if ix < 0 or iy < 0 or ix >= width - 1 or iy >= height - 1:
            continue
        ax, ay, v = fx - ix, fy - iy, light[i]
        picture[iy, ix] += v * (1 - ax) * (1 - ay)
        picture[iy, ix + 1] += v * ax * (1 - ay)
        picture[iy + 1, ix] += v * (1 - ax) * ay
        picture[iy + 1, ix + 1] += v * ax * ay


@njit(fastmath=True, cache=True)
def discs(picture, x, y, radius, light):
    """Adds larger round dots with a soft edge, for the few particles near the lens."""
    height, width = picture.shape
    for i in range(x.size):
        r = radius[i]
        for py in range(max(0, int(y[i] - r - 1)), min(height - 1, int(y[i] + r + 1)) + 1):
            for px in range(max(0, int(x[i] - r - 1)), min(width - 1, int(x[i] + r + 1)) + 1):
                inside = r + .5 - math.hypot(px + .5 - x[i], py + .5 - y[i])
                if inside > 0:
                    picture[py, px] += light[i] * min(1., inside)


@njit(fastmath=True, cache=True)
def blur_rows(picture, weights):
    """Replaces every pixel by the weighted average of its row. The edge pixels count again for those outside."""
    height, width = picture.shape
    r = weights.size // 2
    result, row = np.zeros_like(picture), np.empty(width + 2 * r, picture.dtype)
    for y in range(height):
        row[:r], row[r:r + width], row[r + width:] = picture[y, 0], picture[y], picture[y, -1]
        # One weight after the other for the whole row: the processor then works on several pixels at once.
        for j in range(weights.size):
            for x in range(width):
                result[y, x] += row[x + j] * weights[j]
    return result


def blur(picture, size):
    """A round (Gaussian) blur, done as rows and then columns: the same picture for a fraction of the work."""
    r = max(1, int(size * 2.8))
    weights = np.exp(-.5 * (np.arange(-r, r + 1) / size) ** 2).astype(np.float32)
    weights /= weights.sum()
    return blur_rows(blur_rows(picture, weights).T.copy(), weights).T


def glow(picture, size, step=4):
    """A wide, soft light. It has no detail, so it is worked out on a picture that is [step] times smaller."""
    height, width = picture.shape
    h, w = height // step, width // step
    small = picture[:h * step, :w * step].reshape(h, step, w, step).mean((1, 3))
    small = blur(small, size / step).astype(np.float32)
    return np.asarray(Image.fromarray(small).resize((width, height), Image.BICUBIC))


def smooth(x):
    """Goes from 0 to 1 while x does, and starts and ends gently."""
    x = np.clip(x, 0, 1)
    return x * x * (3 - 2 * x)


@functools.cache
def _font(size, weight):
    """Loads the letters once for each size and weight."""
    font = ImageFont.truetype(LETTERS, size)
    font.set_variation_by_axes([weight])
    return font


def font(size, weight):
    """The letters in this size and weight. Weights go in steps of ten between 300 and 900, so that few are loaded."""
    return _font(size, max(300, min(900, int(weight / 10) * 10)))


class Sheet:
    """A transparent sheet with words on it."""

    def __init__(self, width, height):
        self.image = Image.new("L", (width, height))
        self.pen = ImageDraw.Draw(self.image)

    def line(self, words, x, y, size, weight=500, spacing=0, centred=False, strength=1):
        """Writes one line. The weight can be a function of the place in the line (0 to 1), so that words can swell."""
        weigh = weight if callable(weight) else lambda _: weight
        fonts = [font(size, weigh(i / max(1, len(words) - 1))) for i in range(len(words))]
        steps = [f.getlength(letter) + spacing for f, letter in zip(fonts, words)]
        if centred:
            x -= (sum(steps) - spacing) / 2
        for letter, f, step in zip(words, fonts, steps):
            self.pen.text((x, y), letter, round(255 * strength), font=f, anchor="ls")
            x += step

    def light(self):
        """The sheet as numbers from 0 to 1."""
        return np.asarray(self.image, np.float32) / 255


class Out:
    """The picture while it is made: three sizes of dots, the dots near the lens, and the solid blocks."""

    def __init__(self, width, height):
        self.width, self.height = width, height
        self.dots = [np.zeros((height, width), np.float32) for _ in range(3)]
        self.near = np.zeros((height, width), np.float32)
        self.solid = np.zeros((height, width), np.float32)

    def clear(self):
        """Empties everything for the next moment of the film."""
        for layer in (*self.dots, self.near, self.solid):
            layer[:] = 0

    def add(self, x, y, light, size):
        """Adds dots. Size 0 is fine, 1 is soft and 2 glows."""
        splat(self.dots[size], *(np.asarray(v, np.float32) for v in (x, y, light)))

    def disc(self, x, y, radius, light):
        """Adds round dots that are out of focus."""
        discs(self.near, *(np.asarray(v, np.float32) for v in (x, y, radius, light)))

    def rect(self, x, y, width, height, light, corner=3):
        """A solid with soft corners, lit from above. Where two overlap, the brighter one is seen."""
        right, bottom = x + width, y + height
        top, end = max(0, int(y) - 1), min(self.height, int(bottom) + 2)
        left, stop = max(0, int(x) - 1), min(self.width, int(right) + 2)
        if top >= end or left >= stop:
            return
        py, px = np.mgrid[top:end, left:stop] + .5
        # How far each pixel is outside the shape. Negative is inside, and the last half pixel makes the soft edge.
        ax = np.abs(px - (x + right) / 2) - (right - x) / 2 + corner
        ay = np.abs(py - (y + bottom) / 2) - (bottom - y) / 2 + corner
        outside = np.hypot(np.maximum(ax, 0), np.maximum(ay, 0)) + np.minimum(np.maximum(ax, ay), 0) - corner
        block = np.clip(.5 - outside, 0, 1) * light * (1 - .22 * (py - y) / (bottom - y))
        place = self.solid[top:end, left:stop]
        np.maximum(place, block, out=place)
