"""The panels of the page: how large each one is, which way the thread takes, what stands in it and what it says.

Every panel has two shapes: wide (1280 pixels) for computers and narrow (720) for phones. The thread leaves one panel
where it enters the next, so the page reads as one picture.
"""
import math
import numpy as np
from field import TAU, T, Dust, Path, Thread, World, hand
from forms import Arch, Beam, Board, Cloud, Device, Hole, Horizon, Ruler, Sun, Water, clock, gem, moment, monument


class Panel:
    """One panel while it is put together. It starts as an empty room with dust in it."""

    def __init__(self, wide, height, seed, ghost=None, amp=7., dust=2400):
        self.width, self.height = 1280 if wide else 720, height
        self.world = World(self.width, height, seed, ghost, amp)
        area = self.width * height
        self.things = [Dust(self.world, int(dust * area / 1e6), int(area / 7e4))]
        self.lines = []  # words that stand still, as arguments of Sheet.line
        self.live = None  # writes the words that change, called with a sheet and the time
        self.buttons = []  # (words, left, top, size)

    def add(self, *things):
        """Puts things into the room, from back to front."""
        self.things += things

    def thread(self, *stops, **look):
        """Lets the thread run through these stops."""
        self.add(Thread(self.world, Path.through(*stops), **look))

    def say(self, *line, **more):
        """Writes one line of words."""
        self.lines.append((line, more))

    def title(self, x, y, size, head, over, lines, small, motto=None):
        """The usual words of a panel: the name, a word above it, a motto and some plain lines below."""
        self.say(over, x + 3, y - size * .98, size * .40)
        self.say(head, x, y, size, rise, -size * .02)
        y += small * 1.98
        if motto:
            self.say(motto, x + 4, y, small * 1.16, 620)
            y += small * 1.75
        for line in lines:
            self.say(line, x + 4, y, small)
            y += small * 1.36

    def shine(self, lines):
        """Large lines over which a light passes: (words, x, y, size, weight at rest, when the light comes)."""
        def live(sheet, t):
            """Writes the lines as they look at this time."""
            for words, x, y, size, rest, at in lines:
                sheet.line(words, x, y, size, lambda k: rest(k) + (880 - rest(k)) * wave(k, t, at), -size * .02)
        self.live = live


def rise(k):
    """The names grow heavier from the first letter to the last."""
    return 300 + 520 * k ** 2


def wave(k, t, at):
    """The light that passes over a line of words."""
    q = (t / T - at) % 1 / .34 * 1.7 - .35
    return math.exp(-((k - q) / .2) ** 2)


YEARS = [2026, 2221, 2416, 2610, 2805, 3000]
NAMES = ["Holdings", "Intelligence", "Luxury", "Media"]


def time(wide):
    """The line of time from this year to the year 3000. The page shows it as four pictures, one for each company."""
    def ghost(t):
        """The unseen hand follows the present."""
        q, strength = clock(t)
        return moment(q, p.width), 70, 90, 20 * strength

    p = Panel(wide, 184 if wide else 176, 2, ghost, amp=4.)
    p.add(Ruler(p.world, *((4, 160, 8) if wide else (6, 90, 8))))

    def live(sheet, t):
        """The year above the line, and the names below it, which grow when the present reaches them."""
        q, strength = clock(t)
        i = min(4, int(q))
        now, after = YEARS[i], YEARS[i + 1]
        if strength > .02:
            year = str(round(now + (after - now) * (q - i)))
            sheet.line(year, moment(q, p.width), 112, 42 if wide else 38, 520, centred=True, strength=strength)
        for j, name in enumerate(NAMES, 1):
            near = math.exp(-((q - j) / .33) ** 2)
            sheet.line(name, moment(j, p.width), *((156, 34) if wide else (148, 29)), 420 + 440 * near, centred=True)

    p.live = live
    return p


def hero(wide):
    """The opening: a black hole, from which the thread begins."""
    x, y, size, out = (866, 322, 292, 960) if wide else (392, 330, 226, 660)
    p = Panel(wide, 890 if wide else 1230, 3, hand(x, y, size * 1.35, size * .42, size * .36, 34))
    p.add(Hole(p.world, x, y, size))
    p.thread((x + size * 1.02, y - size * .02, 7.5), (out + (34 if wide else 0), y + size * .98, 2.1),
             (out, p.height - 60, 1), (out, p.height, 1), density=26, fade=(.22, 0))
    if wide:
        p.say("Some build for the year. We build for generations.", 44, 672, 36, 560)
        p.say("Senior AI engineer. Quantitative trader.", 44, 724, 36, 430)
    else:
        p.say("Some build for the year.", 42, 888, 40, 580)
        p.say("We build for generations.", 42, 940, 40, 580)
        p.say("Senior AI engineer.", 42, 1008, 40, 430)
        p.say("Quantitative trader.", 42, 1060, 40, 430)
    left, first, second, size = (40, 474, 600, 130) if wide else (38, 690, 808, 122)
    p.shine([("The house", left, first, size, lambda k: 300 + 260 * k ** 2, 0),
             ("of Cucer.", left, second, size, lambda k: 300 + 420 * k ** 2, .10)])
    p.buttons = [("Enter the house", 44, 762, 33) if wide else ("Enter the house", 42, 1094, 38)]
    return p


def helix(cx, cy, rx, ry, height, start, end, bottom):
    """Round the monument, once and a half, on the way down. Behind the stone the thread is darker."""
    a, k = np.linspace(-TAU / 4, -TAU / 4 + TAU * 1.5, 420), np.linspace(0, 1, 420)
    reach = np.sin(k * math.pi) ** .55
    x, y = cx + np.cos(a) * rx * reach, cy - height / 2 + height * k + np.sin(a) * ry * reach
    above = Path.through((start, 0, 1), (x[0], y[0], .8)).points
    below = Path.through((x[-1], y[-1], .8), (end, bottom, 1)).points
    around = np.stack([x, y, np.where(np.sin(a) < -.05, .79, .8)], 1)
    return Path.softened(np.concatenate([above[:-1], around, below[1:]]), 14)


def holdings(wide):
    """A monument of five steps, and the thread that winds around it."""
    x, y, size = (940, 360, 172) if wide else (360, 350, 168)
    p = Panel(wide, 700 if wide else 1170, 11, hand(x, y, size * 1.2, size * .7, size * .42, 24))
    p.add(Cloud(p.world, monument(p.world.chance, 60000), x, y + 18, size, .34, 4, 1.9))
    around = x, y + 16, size * 1.62, size * .42, size * 1.9
    if wide:
        path = helix(*around, 960, 960, p.height)
    else:
        path = Path(np.concatenate([helix(*around, 660, 664, 640).points[:-1],
                                    Path.through((664, 640, 1), (660, p.height, 1)).points]))
    p.add(Thread(p.world, path, density=16))
    words = (["Private capital, proprietary trading,", "long-term ownership."] if wide
             else ["Private capital,", "proprietary trading,", "long-term ownership."])
    p.title(*((40, 330, 122) if wide else (38, 840, 116)), "Holdings", "Cucer", words, 33 if wide else 38,
            "Holdings that outlive us.")
    return p


def intelligence(wide):
    """One app that becomes a phone, another phone and a computer."""
    x, y, size = (322, 400, 262) if wide else (360, 390, 288)
    p = Panel(wide, 860 if wide else 1380, 5, hand(x, y, size * 1.1, size * .9, size * .34, 18))
    p.thread((960 if wide else 660, 0, 1), (x, y - size * .86, 1), fade=(0, .06))
    below = [(x, p.height - 90, 1), (320, p.height, 1)] if wide else [(660, 820, 1), (660, p.height, 1)]
    p.thread((x, y + size * .86, 1), *below, fade=(.06, 0))
    p.add(Device(p.world, x, y, size, 52000))
    left, top, small = (650, 330, 33) if wide else (38, 890, 38)
    words = (["Android and iOS apps, websites,", "Kotlin Multiplatform, AI assistants,", "automation and integrations."] if wide
             else ["Android and iOS apps,", "Kotlin Multiplatform, websites,", "AI assistants, automation."])
    p.title(left, top, 112, "Intelligence", "Cucer", words, small, "Intelligence that outlives us.")
    p.buttons = [("See the app", left + 2, top + small * (1.98 + 1.75 + 1.36 * len(words) - .45), small)]
    return p


def red_blocks(wide):
    """A doorway in which a real round of the game is played. The finished rows run into the thread below."""
    x, floor, cell = (960, 745, 42) if wide else (360, 850, 46)
    rows, half = 12, 5 * cell + 18
    spring = floor - rows * cell + math.sqrt(half * half - (5 * cell) ** 2)  # where the walls end and the arch begins
    p = Panel(wide, 860 if wide else 1430, 8, amp=3.)
    board = Board(p.world, x, floor, cell, rows)
    p.thread((320 if wide else 660, 0, 1), (x, spring - half, 1))
    for side in (-1, 1):
        u, wall = np.linspace(0, TAU / 4, 160), x + side * half
        px = np.r_[x + side * half * np.sin(u), np.full(120, wall), np.linspace(wall, x, 120)]
        py = np.r_[spring - half * np.cos(u), np.linspace(spring, floor + 16, 120), np.full(120, floor + 16)]
        p.add(Arch(p.world, Path(np.stack([px, py, np.full(px.size, .62)], 1)), board, density=9))
    out = 960 if wide else 660
    p.thread((x, floor + 16, 1), (out, p.height - (1 if wide else 470), 1), (out, p.height, 1))
    p.add(board)
    left, top, small = (40, 400, 33) if wide else (38, 1105, 38)
    words = (["A falling blocks game in one colour.", "Android, iOS, desktop and web."] if wide
             else ["A falling blocks game", "in one colour. Android, iOS,", "desktop and web."])
    p.title(left, top, 122 if wide else 114, "Red Blocks", "Made by Intelligence", words, small)
    p.buttons = [("See the code", left + 2, top + small * (1.98 + 1.36 * len(words) - .35), small)]
    return p


def luxury(wide):
    """A cut stone. The thread enters it as one line of light and leaves it as seven."""
    x, y, size = (326 if wide else 360), 330, 206
    p = Panel(wide, 720 if wide else 1130, 21, hand(x, y, size * 1.3, size * .8, size * .40, 24))
    out, bottom = (330 if wide else 660), p.height
    p.thread((960 if wide else 660, 0, 1), (x, y - size * .5, .7), fade=(0, .05))
    p.add(Cloud(p.world, gem(p.world.chance, 52000), x, y + 10, size, .24, 8, 1.5))
    top, low = y - size * .45, y + size * .98
    for a in np.arange(-3, 4) / 3:
        p.thread((x, top, .3), (x + a * size * .8, top + size * .55, .5), (x, low, .4),
                 (out, min(bottom - 40, low + 210), 1), (out, bottom, 1), density=4.6, wide=.7, fade=(.10, 0))
    words = (["Rare and pre-owned luxury pieces.", "Jewelry with character."] if wide
             else ["Rare and pre-owned", "luxury pieces.", "Jewelry with character."])
    p.title(*((650, 310, 122) if wide else (38, 800, 116)), "Luxury", "Cucer", words, 33 if wide else 38,
            "Luxury that outlives us.")
    return p


def media(wide):
    """The thread falls into still water, and its rings carry everything they meet."""
    x, y, size = (930, 390, 240) if wide else (360, 380, 226)
    p = Panel(wide, 700 if wide else 1090, 34, hand(x, y, size * 1.2, size * .4, size * .34, 14))
    p.thread((330 if wide else 660, 0, 1), (x, 150, .8), (x, y - 6, .45), fade=(0, .05))
    p.add(Water(p.world, x, y, size))
    out = 950 if wide else 660
    p.thread((x, y + size * .36, 2.6), (out, p.height - (60 if wide else 430), 1), (out, p.height, 1), fade=(.2, 0))
    p.title(*((40, 330, 122) if wide else (38, 770, 116)), "Media", "Cucer",
            ["Brand films, founder stories,", "newsletters and books."], 33 if wide else 38, "Seconds that outlive us.")
    return p


def rules(wide):
    """Four rules, read one after the other by a passing light."""
    width, height = (1280, 640) if wide else (720, 1010)
    p = Panel(wide, height, 55, hand(width / 2, height / 2, width * .42, height * .36, 120, 30), dust=2600)
    start, out = (950, 1196) if wide else (660, 660)
    p.thread((start, 0, 1), (out, 150, 1), (out, height, 1))
    if wide:
        words = ["Built with AI, finished by hand.", "Rarity over quantity.", "Risk first. Return second.", "Every piece, yours to keep."]
        places = [(40, 210 + i * 108, 84) for i in range(4)]
    else:
        words = ["Built with AI,", "finished by hand.", "Rarity", "over quantity.", "Risk first.", "Return second.", "Every piece,", "yours to keep."]
        places = [(38, 190 + i * 78 + i // 2 * 36, 72) for i in range(8)]
    p.shine([(line, *place, lambda _: 320, i * .62 / len(words)) for i, (line, place) in enumerate(zip(words, places))])
    return p


def door(wide):
    """An open door with a sun behind it. Here the thread ends, and the visitor can write."""
    x, floor, half, spring = (960, 640, 150, 250) if wide else (360, 560, 150, 230)
    p = Panel(wide, 860 if wide else 1260, 89, hand(x, floor - 190, 260, 120, 90, 26))
    p.thread((1196 if wide else 660, 0, 1), (x, spring - half, 1))
    for side in (-1, 1):
        u = np.linspace(0, TAU / 4, 160)
        px = np.r_[x + side * half * np.sin(u), np.full(200, x + side * half)]
        py = np.r_[spring - half * np.cos(u), np.linspace(spring, floor + 20, 200)]
        p.add(Thread(p.world, Path(np.stack([px, py, np.full(px.size, .8)], 1)), fade=(0, .04)))
    p.add(Sun(p.world, x, floor - 118, 112, (x, half - 16, spring, floor)))
    p.add(Beam(p.world, x, floor + 4, half - 10, p.height))
    p.add(Horizon(p.world, x, floor - 2, 2600 if wide else 1500))
    left, top, small = (40, 300, 33) if wide else (38, 860, 38)
    words = (["For founders, brands and collectors", "who think in decades, not quarters."] if wide
             else ["For founders, brands", "and collectors who think", "in decades, not quarters."])
    p.say("The door", left, top, 122 if wide else 116, rise, -2.4)
    for i, line in enumerate(words):
        p.say(line, left + 4, top + small * 1.75 + i * small * 1.36, small, 540)
    p.buttons = [("Message me", left + 2, top + small * (1.75 + 1.36 * len(words) - .35), small)]
    return p


PANELS = {"time": time, "hero": hero, "holdings": holdings, "intelligence": intelligence, "red-blocks": red_blocks,
          "luxury": luxury, "media": media, "rules": rules, "door": door}
