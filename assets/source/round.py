"""A real round of Red Blocks for the film. It is built backwards, so the board ends empty and the film can start again.

First a wall of 9 by 8 cells is filled exactly with pieces. Then an order is looked for in which every piece can fall
straight into its place. Two upright I pieces in the last column finish four rows each, and nothing is left.
"""
import random

WIDTH, HEIGHT = 9, 8
SHAPES = {
    "O": [(0, 0), (1, 0), (0, 1), (1, 1)], "T": [(0, 0), (1, 0), (2, 0), (1, 1)], "S": [(0, 0), (1, 0), (1, 1), (2, 1)],
    "Z": [(1, 0), (2, 0), (0, 1), (1, 1)], "L": [(0, 0), (1, 0), (2, 0), (2, 1)], "J": [(0, 0), (1, 0), (2, 0), (0, 1)],
    "I": [(0, 0), (1, 0), (2, 0), (3, 0)],
}


def turns(cells):
    """All different ways a piece can lie, each moved into the corner."""
    seen = set()
    for _ in range(4):
        cells = [(y, -x) for x, y in cells]
        left, low = min(x for x, _ in cells), min(y for _, y in cells)
        cells = sorted((x - left, y - low) for x, y in cells)
        seen.add(tuple(cells))
    return sorted(seen)


KINDS = [(kind, cells) for kind, shape in SHAPES.items() for cells in turns(shape)]


def tiling(chance):
    """Fills the wall exactly, always the lowest gap first. Goes back when it is stuck, and gives up after a while."""
    filled, pieces, tries = set(), [], 60000

    def fill():
        """Fills the next gap and then the rest. False when that is impossible."""
        nonlocal tries
        tries -= 1
        if tries < 0:
            return False
        gap = next(((x, y) for y in range(HEIGHT) for x in range(WIDTH) if (x, y) not in filled), None)
        if gap is None:
            return True
        # Kinds that were used less come first, so that the round looks varied.
        used = [kind for kind, _ in pieces]
        kinds = KINDS[:]
        chance.shuffle(kinds)
        kinds.sort(key=lambda it: used.count(it[0]) + chance.random())
        for kind, shape in kinds:
            if kind == "I" and "I" in used:
                continue
            foot = next(x for x, y in shape if y == 0)
            cells = [(gap[0] + x - foot, gap[1] + y) for x, y in shape]
            if any(not 0 <= x < WIDTH or y >= HEIGHT or (x, y) in filled for x, y in cells):
                continue
            filled.update(cells)
            pieces.append((kind, cells))
            if fill():
                return True
            pieces.pop()
            filled.difference_update(cells)
        return False

    return pieces if fill() else None


def order(chance, pieces):
    """An order in which every piece can fall straight into place, or None. Lower ones tend to come first."""
    owner = {cell: i for i, (_, cells) in enumerate(pieces) for cell in cells}
    below = [{owner[x, low] for x, y in cells for low in range(y)} - {i} for i, (_, cells) in enumerate(pieces)]
    done = []
    while len(done) < len(pieces):
        free = [i for i in range(len(pieces)) if i not in done and below[i] <= set(done)]
        if not free:
            return None
        done.append(min(free, key=lambda i: min(y for _, y in pieces[i][1]) + chance.random() * 2.2))
    return [pieces[i] for i in done]


def find():
    """The first round in which the lower half is complete after 11 to 14 pieces, which suits the length of the film."""
    for seed in range(1, 500):
        chance = random.Random(seed)
        wall = tiling(chance)
        pieces = wall and order(chance, wall)
        if not pieces:
            continue
        half = next(i for i in range(len(pieces) + 1) if sum(y < 4 for _, cells in pieces[:i] for _, y in cells) == WIDTH * 4)
        if 11 <= half <= 14:
            first, second = (("I", [(WIDTH, y) for y in rows]) for rows in (range(4), range(4, 8)))
            return pieces[:half + 1] + [first] + pieces[half + 1:] + [second]
    raise LookupError("no round was found")


ROUND = find()
