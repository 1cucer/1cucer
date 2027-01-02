"""Films one panel of the profile: every particle has its own place, weight and path, and one field moves them all together.

Usage: python3 film.py PANEL FORM OUT_DIR [--frames 0.5,5.2 [--light]]
FORM is wide or narrow. Without --frames it writes the whole film as raw grey pictures, which encode.sh turns into a
looping picture, and the stills for visitors who prefer less motion. With --frames it writes single pictures to look at.

The parts: draw.py is the ink, field.py moves things, forms.py builds them, and panels.py says what stands where.
"""
import argparse, functools, pathlib
from multiprocessing import Pool
import numpy as np
from PIL import Image
from draw import Out, Sheet, blur, font, glow
from field import T
from panels import PANELS

FPS = 30
RED, BLACK = np.array([224, 0, 0], np.float32), np.zeros(3, np.float32)


@functools.cache
def film(name, form):
    """Prepares a panel. Returns a function that gives the picture at a time in seconds, and the size of the picture."""
    panel = PANELS[name](form == "wide")
    size = panel.width, panel.height
    out, still, plates, ink = Out(*size), Sheet(*size), Out(*size), Sheet(*size)
    for line, more in panel.lines:
        still.line(*line, **more)
    for words, x, y, s in panel.buttons:
        width = font(s * 4, 650).getlength(words) / 4 + s * 2.1
        plates.rect(x, y, width, s * 2.1, 1.12, s * 2.1 / 2)
        ink.line(words, x + width / 2, y + s * 1.4, s, 650, centred=True)
    plate, ink, still = plates.solid, ink.light(), still.light()

    def quiet(words):
        """Where words stand, and a little around them, the particles are dimmed."""
        return np.clip(glow(words, 9) * 2.6, 0, 1)

    still_quiet = quiet(still)

    def picture(t):
        """The picture at second t, from 0 (dark) to 1 (bright)."""
        out.clear()
        for thing in panel.things:
            thing(t, out)
        words, calm = still, still_quiet
        if panel.live:
            sheet = Sheet(*size)
            panel.live(sheet, t)
            words = np.maximum(still, sheet.light())
            calm = quiet(words)
        fine, soft, sparks = out.dots
        dots = (blur(fine, .42) * .62 + blur(soft, .5208) * 1.15 + blur(sparks, .882) * 3.1) * 1.45
        dots = dots * (1 - .72 * calm) + blur(out.near, 1.6) * (1 - .5 * calm)
        # The last step works like film: twice the light is not twice as bright, so nothing ever burns out.
        light = 1 - np.exp(-(dots * 1.55 + glow(dots, 7) * .55 + glow(dots, 26, 8) * .40))
        light = np.maximum(light, out.solid)
        # Buttons lie on top, and their words are cut out of them.
        light = np.maximum(light * (1 - np.minimum(plate, 1)), np.minimum(plate * 1.2, 1)) * (1 - ink)
        return np.maximum(light, words * (1 - ink))

    return picture, size


def paint(light, theme):
    """Gives the picture its colour: red on black for the dark theme, black on red for the light one."""
    ground, colour = (BLACK, RED) if theme == "dark" else (RED, BLACK)
    return Image.fromarray(np.clip(ground + (colour - ground) * light[..., None] + .5, 0, 255).astype(np.uint8))


def shot(job):
    """One picture of the film as bytes. Runs in several processes at once."""
    name, form, i = job
    return (np.clip(film(name, form)[0](i / FPS), 0, 1) * 255 + .5).astype(np.uint8).tobytes()


def main():
    """Reads the command and writes the files."""
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("panel", choices=PANELS)
    parser.add_argument("form", choices=["wide", "narrow"])
    parser.add_argument("out", type=pathlib.Path)
    parser.add_argument("--frames", help="times in seconds, separated by commas")
    parser.add_argument("--light", action="store_true", help="write the frames in the light theme too")
    a = parser.parse_args()
    name, form = a.panel, a.form
    picture, (width, height) = film(name, form)
    if a.frames:
        for t in a.frames.split(","):
            for theme in ["dark", "light"][:1 + a.light]:
                paint(picture(float(t)), theme).save(a.out / f"{name}-{form}-{t}{'-light' * (theme == 'light')}.png")
        return
    with Pool(3) as pool, open(a.out / f"{name}-{form}.gray", "wb") as raw:
        raw.writelines(pool.imap(shot, [(name, form, i) for i in range(int(T * FPS))], 8))
    (a.out / f"{name}-{form}.size").write_text(f"{width} {height}")
    # The line of time is cut into four pictures, so that each company leads to its own page.
    parts, step = (["1", "2", "3", "4"], width // 4) if name == "time" else ([""], width)
    light = picture(3.2 if name == "time" else 5.2)
    for theme in ("dark", "light"):
        for k, part in enumerate(parts):
            still = paint(light, theme).crop((k * step, 0, (k + 1) * step, height))
            still.save(a.out / f"{name}{part}-{form}-{theme}.webp", quality=82, method=5)


if __name__ == "__main__":
    main()
