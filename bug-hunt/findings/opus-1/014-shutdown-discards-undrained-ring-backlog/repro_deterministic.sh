#!/bin/bash
# Deterministic, load-independent variant: ./repro_deterministic.sh [PYVER] [RUNS]  (default 3.12, 3)
D=$(cd "$(dirname "$0")" && pwd); V=${1:-3.12}; N=${2:-3}; OUT=$HOME/.cache/opus-1-weights/repro006d
for r in $(seq 1 $N); do
  SCRIPT=tail3.py "$D/run.sh" $V $OUT/gap0-$r THREADS=8 BURN=0.5 GAP=0 | grep -v EXIT=0; python3.15 "$D/analyze_tail3.py" $OUT/gap0-$r
done
SCRIPT=tail3.py "$D/run.sh" $V $OUT/control THREADS=8 BURN=0.5 GAP=0.1 | grep -v EXIT=0; python3.15 "$D/analyze_tail3.py" $OUT/control
