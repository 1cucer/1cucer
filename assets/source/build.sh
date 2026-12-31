#!/bin/bash
# Films every panel again, in both shapes and both colours, then writes the page. Takes about 40 minutes.
# The Cucer Bank panel is not filmed here: its scene is cucer-bank.html, and its films stay as they are.
# Needs python3 with numpy, numba and Pillow, and ffmpeg with libaom.
set -e; here=$(cd "$(dirname "$0")" && pwd); work=$(mktemp -d); cd "$work"; mkdir t out
for form in wide narrow; do for panel in time hero holdings intelligence red-blocks luxury media rules door; do
  python3 "$here/film.py" $panel $form t
  for theme in dark light; do bash "$here/encode.sh" $panel-$form $theme 49; done
  rm t/$panel-$form.gray
done; done
mkdir -p "$here/../motion"; cp out/*.avif t/*.webp "$here/../motion/"; python3 "$here/page.py" "$here/../../README.md"
