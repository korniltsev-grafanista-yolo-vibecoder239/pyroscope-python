#!/bin/bash
# One command: ./repro.sh [PYVER] [RUNS]   (default 3.12, 3 runs). PROBE=1 also prints which threads sat in threading._limbo.
D=$(cd "$(dirname "$0")" && pwd); V=${1:-3.12}; N=${2:-3}; OUT=$HOME/.cache/opus-1-weights/repro005
for r in $(seq 1 $N); do
  SCRIPT=race_register.py "$D/run.sh" $V $OUT/run$r N=200 S=10 DELAY=0.005 DUR=1 CONTEND=1 PROBE=1 | grep -E "unarmed|limbo"
  python3.15 "$D/analyze_race.py" $OUT/run$r
done
