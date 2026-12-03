#!/bin/bash
# One pure-Python thread (holds the GIL) + one thread in hashlib.sha256 on an 8 MiB buffer (GIL released), 6 s, 100 Hz.
set -u
cd "$(dirname "$0")"
export RUNS=${RUNS:-$PWD/runs}
for v in ${PYVERS:-3.12}; do for impl in "IMPL=signal TIMER=ctimer" "IMPL=signal TIMER=itimer" "IMPL=pyspy"; do for g in 1 0; do
  echo "py$v $impl gil_only=$g: $(./run1.sh $v gil-$v-$g-${impl// /_} $impl GIL_ONLY=$g RATE=100 WORKERS=py:1,hash:1 DUR=6 2>&1 | grep -E '  (py|hash|\[)' | tr -s ' ' | tr '\n' ' ')"
done; done; done
