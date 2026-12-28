#!/bin/sh
# Run from a newly staged shot directory with the virtual environment active.
set -eu
mkdir -p build/bg build/suit build/final build/tests review/thumbs
python src/storm.py --check-inputs
sh src/compile.sh
if ! test -s build/noise.vol; then python src/noise.py; fi
python src/sound.py
python src/storm.py 1920 10 run 1 127
python src/storm.py 1920 5 run 128 375
python src/storm.py 1920 5 run 376 711
SAMPLES=12 python src/shot.py save
python refs/curves.py -- "JOVIAN - DEEP.blend"
TOGETHER=1 SAMPLES=10 python src/shot.py run 1 375
TOGETHER=1 SAMPLES=12 python src/shot.py run 376 711
python src/master.py export
python src/verify_scene.py
sh src/qa.sh
python src/stills.py
