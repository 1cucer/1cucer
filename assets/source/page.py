"""Writes README.md: every picture is a film, with a still for those who prefer less motion.

Usage: python3 page.py README.md
GitHub shows no scripts and no styles on a profile, so the whole page is made of pictures that are links.
"""
import itertools, sys

HOUSE = "https://github.com/houseofcucer"  # where the button of the opening leads; one day the website of the house
LINKEDIN, GITHUB = "https://www.linkedin.com/", "https://github.com/thecucer/"
COMPANY, WRITE = LINKEDIN + "company/cucer-", LINKEDIN + "in/cucer"
FILMS = "./assets/motion/"

# The line of time: one picture for each company, with the year it is meant to reach.
TIME = [("Holdings", 2221), ("Intelligence", 2416), ("Luxury", 2610), ("Media", 2805)]
# The panels from top to bottom: the name of the film, the words for those who cannot see it, and where a press leads.
PANELS = [
    ("hero", "The house of Cucer. Some build for the year. We build for generations. Senior AI engineer. Quantitative trader. Enter the house.", HOUSE),
    ("holdings", "Cucer Holdings. Holdings that outlive us. Private capital, proprietary trading, long-term ownership.", COMPANY + "holdings"),
    ("intelligence", "Cucer Intelligence. Intelligence that outlives us. Android and iOS apps, websites, Kotlin Multiplatform, AI assistants, automation and integrations. See the app.", GITHUB + "cucer-intelligence"),
    ("cucer-bank", "Cucer Bank, made by Intelligence. One account, 2,000 futures. See which ones a payment brings down. A demo. See the code.", GITHUB + "cucer-bank"),
    ("red-blocks", "Red Blocks, made by Intelligence. A falling blocks game in one colour. Android, iOS, desktop and web. See the code.", HOUSE + "/red-blocks"),
    ("luxury", "Cucer Luxury. Luxury that outlives us. Rare and pre-owned luxury pieces. Jewelry with character.", COMPANY + "luxury"),
    ("media", "Cucer Media. Seconds that outlive us. Brand films, founder stories, newsletters and books.", COMPANY + "media"),
    ("rules", "Built with AI, finished by hand. Rarity over quantity. Risk first. Return second. Every piece, yours to keep.", WRITE),
    ("door", "The door. For founders, brands and collectors who think in decades, not quarters. Message me.", WRITE),
]


def picture(name, words, url, width="100%"):
    """One film as a link. The browser takes the first of eight files that fits: less motion, screen, and theme."""
    sources = ""
    for still, wide, dark in itertools.product((True, False), repeat=3):
        asks = [ask for wanted, ask in ((still, "(prefers-reduced-motion: reduce)"), (wide, "(min-width: 768px)"),
                                        (dark, "(prefers-color-scheme: dark)")) if wanted]
        media = f' media="{" and ".join(asks)}"' if asks else ""
        file = f'{FILMS}{name}-{"wide" if wide else "narrow"}-{"dark" if dark else "light"}'
        sources += f'<source{media} srcset="{file}.webp">' if still else f'<source{media} srcset="{file}.avif" type="image/avif">'
    image = f'<img alt="{words}" src="{FILMS}{name}-wide-dark.webp" width="{width}" align="top">'
    return f'<a href="{url}"><picture>{sources}{image}</picture></a>'


films = [picture(f"time{i}", f"Cucer {name}, {year}", COMPANY + name.lower(), "25%") for i, (name, year) in enumerate(TIME, 1)]
films += [picture(*panel) for panel in PANELS]
visitors = "https://komarev.com/ghpvc/?username=thecucer&base=110&color=E00000&style=flat-square&label=visitors+to+the+house"
with open(sys.argv[1], "w", encoding="utf-8") as page:
    page.write(f'<p align="center">{"".join(films)}</p>\n\n<p align="center"><img alt="Profile views" src="{visitors}"></p>\n')
