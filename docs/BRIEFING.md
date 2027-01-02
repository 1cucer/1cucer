# The profile, explained

For anyone who wonders how the page was made: leaders, recruiters, interviewers, and people who have never programmed. Four minutes.

## In one minute

The page at [github.com/thecucer](https://github.com/thecucer) looks like one long film with a red thread running through it. GitHub allows no scripts and no styles on a profile, only text, pictures and links. So every part of the page is a looping picture that is also a link, and the parts are made to fit together without a visible seam.

Nothing in the films was drawn by hand or taken from a stock library. A program places tens of thousands of points, gives each one a path, and works out 360 pictures for every film.

## For leaders: what it shows

| Question | Answer in this project |
| :-- | :-- |
| What was the limit? | No scripts, no styles, no fonts of one's own. The limit decided the form. |
| Who is left out? | Nobody on purpose. People who prefer less motion get still pictures, people who cannot see them get words, and phones get their own shape. |
| What does a visit cost the visitor? | Less than 10 MB of films, or less than 1 MB of stills. A test fails when it becomes more. |
| Can somebody else change it? | Yes. The words and the places are in one file, and one command makes nine of the ten films again. |
| How long does that take? | About 40 minutes on the Mac it was made on, most of it for packing the films. |

## For engineers: the decisions, and what they cost

| Decision | Why | What it costs |
| :-- | :-- | :-- |
| All movement is counted in whole turns of 12 seconds ([`field.py`](../assets/source/field.py)) | The last moment leads into the first, so the loop has no jump | Speeds cannot be chosen freely |
| One field pushes everything ([`World`](../assets/source/field.py)) | Neighbours move together, which the eye reads as air or water | It must be still at the edges, or the panels would not meet |
| Chance with a fixed seed | The same command always makes the same film, so a change in the code can be checked picture by picture | A random number cannot be removed without changing what comes after it |
| Python with numba ([`draw.py`](../assets/source/draw.py)) | Short to write, and the three inner loops run as machine code | A moment of waiting at the first start |
| One colour, painted at the very end | One film gives the dark and the light theme | No second colour is possible |

## How it is tested

- The page must be exactly what its source writes, so nobody can change it by hand and lose the change later.
- Every film and still exists, is what its name says, and none is left over.
- The round of Red Blocks in the film is checked to be a legal one: no piece overlaps, hangs in the air or falls through another.
- Every film ends where it began.

When this code was last rewritten, 90 pictures of the old and the new version were compared. None of their roughly 80 million points differs by more than one of 255 shades, and a picture takes about a fifth less time.

## What is missing

- [The Cucer Bank film is still made by hand](https://github.com/thecucer/thecucer/issues/3).
- How the films look on very old phones was not tried.

## Questions worth asking in an interview

1. **How does a film made of random points loop without a jump?** Every point makes a whole number of turns. See `Dust` in [`field.py`](../assets/source/field.py).
2. **How do you make a round of a game that ends with an empty board?** Start from the full wall and work backwards. See [`round.py`](../assets/source/round.py).
3. **Why are two random numbers drawn and never used?** Look for "Not used" in [`forms.py`](../assets/source/forms.py). Good code says why something strange is there.
4. **How do you rewrite code that only makes pictures, and know that nothing broke?** Keep the old pictures and compare the numbers, not the impression.

Every part of the code, explained first very simply and then for seniors: [the architecture](ARCHITECTURE.md).
