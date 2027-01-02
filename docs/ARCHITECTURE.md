# How the profile is made

Every part is explained twice. First so simply that nobody needs to have programmed before, and right below it for engineers who want the reasons, the costs and the limits. [The briefing](BRIEFING.md) has the short version.

```mermaid
flowchart LR
    panels["panels.py<br>what stands where"] --> film["film.py<br>360 pictures"]
    forms["forms.py<br>the things"] --> panels
    field["field.py<br>movement"] --> forms
    draw["draw.py<br>ink"] --> film
    film --> encode["encode.sh<br>looping picture"] --> page["page.py<br>README.md"]
```

## 1. Movement

**Simply:** imagine dust in a sunbeam. A light wind pushes all of it at once, so neighbours drift together. After twelve seconds every grain is back where it began, and the film can start again without anybody noticing.

**For seniors:** [`World.push`](../assets/source/field.py) adds six plane waves, each with a whole number of turns in twelve seconds. Periodicity is therefore built in and never patched with a cross-fade. The push fades to zero within 90 pixels of the upper and lower edge, which is what lets two separate films meet as one picture. The price is that speeds can only be whole numbers of turns.

## 2. The thread

**Simply:** the red thread is not a line. It is a swarm of tiny lights that fly along the same road and circle around each other.

**For seniors:** [`Path`](../assets/source/field.py) is sampled and read by its length, so the lights keep an even speed through curves. The joins are upright Bézier curves, so the direction is the same on both sides of a seam. Each light makes a whole number of laps. The width of the path is data too: one special width means "passes behind something" and makes the thread darker there. That is compact and a little hidden, so it has a name, `BEHIND`.

## 3. Ink

**Simply:** a dot can stand between two pixels. Then both get a part of its light. That is why slow movement looks smooth and does not jump.

**For seniors:** [`draw.py`](../assets/source/draw.py) adds light into float pictures. `splat` shares each dot between four pixels. Only the three loops that touch every particle or pixel are compiled with numba, and the rest is numpy. A blur runs over the rows and then the columns, so its cost grows with the width and not with its square. The wide glow is worked out on a picture four or eight times smaller, where nobody can see the difference. The last step, `1 - exp(-x)`, works like film, so bright places never burn out.

## 4. The round of Red Blocks

**Simply:** the film must end with an empty board, or it could not start again. So it is planned backwards, like a puzzle: first the finished wall, then the order in which its pieces could have fallen.

**For seniors:** [`round.py`](../assets/source/round.py) fills the wall with a backtracking search that always takes the lowest gap and stops after a budget of tries. `order` then builds a graph of which piece lies under which, and walks it from below. If it has a circle, the seed is thrown away and the next one is tried. The tests check the result as a real game: nothing overlaps, hangs or falls through.

## 5. One colour, two themes

**Simply:** every film is made in grey first. Only at the very end is it dyed: red on black for people who like it dark, black on red for those who like it light.

**For seniors:** the scene is worked out once and coloured twice, in `paint` for stills and by a lookup table in [`encode.sh`](../assets/source/encode.sh) for films. The red of the house is #E00000. It stands in both places, in the scene of Cucer Bank, and in the address of the visitor counter. The films are AV1 without the tools that are expensive to decode, because several play at once, and with a full picture every 40 frames, so that a scene resumes quickly after scrolling.

## 6. The page

**Simply:** the page asks each visitor three things: computer or phone, dark or light, and do you mind movement? Then it sends the one picture that fits.

**For seniors:** [`page.py`](../assets/source/page.py) writes eight sources for each picture, the most specific first, because a browser takes the first that matches. The alternative text carries the words of the film. `README.md` is generated, and a test fails when somebody edits it by hand.

## Where I would go next

1. Make the Cucer Bank film with the same command as the others ([issue 3](https://github.com/thecucer/thecucer/issues/3)).
2. Keep the colour in one place. Today a change of red means four.
