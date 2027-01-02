"""The profile, checked as a visitor meets it: python3 -m unittest discover tests

Needs Python 3.12 or later. The films themselves are only checked where numpy, numba and Pillow are installed.
"""
import importlib.util, pathlib, re, subprocess, sys, tempfile, unittest

ROOT = pathlib.Path(__file__).resolve().parent.parent
SOURCE, MOTION = ROOT / "assets/source", ROOT / "assets/motion"
PAGE = (ROOT / "README.md").read_text("utf-8")
sys.path.insert(0, str(SOURCE))
FILES = set(re.findall(r'(?:src|srcset)="\./([^"]+)"', PAGE))


class Page(unittest.TestCase):
    """What GitHub shows: every film, its words, its link and its still."""

    def test_the_page_is_what_its_source_writes(self):
        """README.md is generated. A change made by hand would vanish the next time the films are made."""
        with tempfile.NamedTemporaryFile(suffix=".md") as out:
            subprocess.run([sys.executable, SOURCE / "page.py", out.name], check=True)
            self.assertEqual(pathlib.Path(out.name).read_text("utf-8"), PAGE)

    def test_every_picture_exists_and_none_is_left_over(self):
        """A missing file is a hole in the page, and a file nobody shows is only weight."""
        self.assertEqual({f for f in FILES if not (ROOT / f).is_file()}, set(), "missing")
        self.assertEqual({p.relative_to(ROOT).as_posix() for p in MOTION.iterdir()} - FILES, set(), "never shown")

    def test_every_panel_has_words_and_a_link(self):
        """The words are read aloud to people who cannot see the films."""
        panels = re.findall(r'<a href="(https://[^"]+)"><picture>.*?<img alt="([^"]*)"', PAGE)
        self.assertEqual(len(panels), PAGE.count("<picture>"), "a panel leads nowhere")
        for url, words in panels:
            self.assertGreater(len(words), 10, url)

    def test_the_opening_leads_into_the_house(self):
        """The first panel carries the button "Enter the house", so a press must arrive there and not at a person."""
        opening = re.search(r'<a href="([^"]+)"><picture>(?:(?!</picture>).)*?motion/hero-', PAGE)
        self.assertEqual(opening[1], "https://github.com/houseofcucer")

    def test_visitors_who_prefer_less_motion_get_stills(self):
        """Some people get dizzy from movement. Their browser must find the stills first."""
        for picture in re.findall(r"<picture>.*?</picture>", PAGE):
            sources = re.findall(r'<source(?: media="([^"]*)")? srcset="([^"]+)"', picture)
            kinds = ["reduce" in media for media, _ in sources]
            self.assertEqual(kinds, sorted(kinds, reverse=True), "the stills must come first, or they are never chosen")
            for media, file in sources:
                self.assertTrue(file.endswith(".webp" if "reduce" in media else ".avif"), file)


class Weight(unittest.TestCase):
    """A profile that loads slowly is not seen. One visitor downloads one shape in one colour."""
    def test_one_visit(self):
        """At most 10 MB of films, or 1 MB of stills."""
        for look in ("wide-dark", "wide-light", "narrow-dark", "narrow-light"):
            films, stills = (sum(p.stat().st_size for p in MOTION.glob("*-%s.%s" % (look, kind))) for kind in ("avif", "webp"))
            self.assertLess(films, 10_000_000, look)
            self.assertLess(stills, 1_000_000, look)

    def test_the_files_are_what_they_say(self):
        """The first bytes of a file tell its real kind, whatever its name is."""
        for p in MOTION.iterdir():
            head = p.read_bytes()[:16]
            self.assertTrue(head[4:12] == b"ftypavis" if p.suffix == ".avif" else head[:4] + head[8:12] == b"RIFFWEBP", p.name)


class Round(unittest.TestCase):
    """The Red Blocks film plays a real round, so it must be a legal one."""
    def test_every_piece_falls_into_place_and_the_board_ends_empty(self):
        from round import ROUND
        board, floor = set(), 0  # places are counted from the first floor; cleared rows only raise it
        for kind, cells in ROUND:
            self.assertEqual(len(set(cells)), 4, kind)
            self.assertFalse(board & set(cells), "two pieces share a place")
            self.assertTrue(all(0 <= x < 10 and y >= floor for x, y in cells))
            self.assertFalse(any((x, above) in board for x, y in cells for above in range(y + 1, 20)), "%s would fall through a block" % kind)
            self.assertTrue(any(y == floor or (x, y - 1) in board for x, y in cells), "%s hangs in the air" % kind)
            board |= set(cells)
            while all((x, floor) in board for x in range(10)):
                board -= {(x, floor) for x in range(10)}
                floor += 1
        self.assertEqual((board, floor), (set(), 8))


@unittest.skipUnless(all(map(importlib.util.find_spec, ("numpy", "numba", "PIL"))), "needs numpy, numba and Pillow")
class Film(unittest.TestCase):
    """The films loop for ever, so the last moment must lead into the first without a jump."""
    def test_every_film_ends_where_it_began(self):
        import numpy as np
        from film import film
        from panels import PANELS
        # Red Blocks starts a new round with the first picture. Its board is checked above instead.
        for name in PANELS.keys() - {"red-blocks"}:
            for form in ("wide", "narrow"):
                with self.subTest(name=name, form=form):
                    picture, (width, height) = film(name, form)
                    first, middle, last = picture(0.), picture(6.), picture(12.)
                    self.assertEqual(first.shape, (height, width))
                    self.assertLess(np.abs(first - last).max(), 1 / 255, "a jump between the end and the beginning")
                    self.assertGreater(np.abs(first - middle).max(), .1, "nothing moves")


if __name__ == "__main__":
    unittest.main()
