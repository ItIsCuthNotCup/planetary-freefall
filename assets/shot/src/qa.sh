#!/bin/sh
# Run from any working directory. Optional positional arguments override the export names.
set -eu
cd "$(dirname "$0")/.."
movie=${1:-JOVIAN - DEEP.mp4}
master=${2:-JOVIAN - DEEP.mov}
if [ -z "${PYTHON:-}" ]; then
    if [ -x .venv/bin/python ]; then PYTHON=.venv/bin/python
    else PYTHON=python3
    fi
fi
"$PYTHON" src/audit.py "$movie" "$master"
if [ -f review/thumbs/0720.png ]; then
    "$PYTHON" src/sheet.py review/thumbs review/shot.jpg 1-720 --cols 5 --step 18 --w 320
fi
tmp=$(mktemp -d review/contact.XXXXXX)
trap 'rm -f "$tmp/encoded.jpg"; rmdir "$tmp"' EXIT
"$PYTHON" tools/check_cut.py "$movie" \
    --at 0,1.1,2.25,3.5,4.4,5.3,6.4,7.4,8.3,9.55,10.1,11.5,12.25,13.35,14.40,15.3,15.625,16.25,17.79,18.58,19.3,20.3,21,21.92,22.72,23.5,24.65,25.65,26.58,27.4,28.46,29.58,29.625 \
    --out "$tmp/encoded.jpg"
mv "$tmp/encoded.jpg" review/encoded.jpg
