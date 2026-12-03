#!/bin/bash
# A worker that blocks all signals (signal.pthread_sigmask(SIG_BLOCK, signal.valid_signals())) burns CPU in masked_leaf,
# a control worker burns in free_leaf, the main thread waits in Thread.join (off CPU). Prints every decoded stack.
set -u
cd "$(dirname "$0")"
export RUNS=${RUNS:-$PWD/runs}
for v in ${PYVERS:-3.10 3.12 3.14}; do for impl in "TIMER=itimer" "TIMER=ctimer" "IMPL=pyspy"; do
  n=mask-$v-${impl//=/-}
  SCRIPT=sigmask.py ./run1.sh $v $n $impl >/dev/null 2>&1
  echo "== py$v $impl measured thread CPU $(cat runs/$n/result.json)"
  python3 decode.py runs/$n/uploads/*.bin | grep "^   \[" | sed 's#/usr/local/lib/python3.1[0-9]/##g; s#/tools/##g'
done; done
