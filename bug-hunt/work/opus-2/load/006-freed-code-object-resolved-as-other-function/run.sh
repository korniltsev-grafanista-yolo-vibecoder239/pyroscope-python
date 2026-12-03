#!/bin/bash
# Samples of a short-lived exec()-compiled function resolved (after its code object was freed and its memory reused)
# as a different function that never executed. Expected: zero frames named cold_<k>_<n>.
set -u
cd "$(dirname "$0")"
export RUNS=${RUNS:-$PWD/runs}
for v in ${PYVERS:-3.10 3.12 3.14}; do
  echo "== py$v CTimer 100 Hz"
  SCRIPT=reuse.py ./run1.sh $v reuse-$v DUR=8 >/dev/null 2>&1
  python3 analyze_reuse.py runs/reuse-$v/result.json runs/reuse-$v/uploads | head -14
done
echo "== py3.12 under drain backlog (16 hash threads, 2000 Hz)"
SCRIPT=reuse.py ./run1.sh 3.12 reuse-load DUR=8 HASH=16 RATE=2000 TAIL=3 >/dev/null 2>&1
python3 analyze_reuse.py runs/reuse-load/result.json runs/reuse-load/uploads | head -14
for impl in "IMPL=pyspy" "TIMER=itimer"; do
  echo "== py3.12 baseline $impl"
  SCRIPT=reuse.py ./run1.sh 3.12 reuse-${impl//=/-} $impl DUR=8 >/dev/null 2>&1
  python3 analyze_reuse.py runs/reuse-${impl//=/-}/result.json runs/reuse-${impl//=/-}/uploads | grep -E "hot_K_N|cold_K_N|MISATTR"
done
