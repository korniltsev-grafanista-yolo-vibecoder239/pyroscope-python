#!/bin/bash
# Threads that each burn CHURN_MS of CPU and exit, 4 at a time, for 6 s, sample_rate=100 (10 ms period).
# Expected: profiled CPU of churn_leaf stacks ~= sum of the threads' time.thread_time().
set -u
cd "$(dirname "$0")"
export RUNS=${RUNS:-$PWD/runs}
for v in ${PYVERS:-3.10 3.12 3.14}; do for ms in 3 8 15 20 50; do for impl in "IMPL=signal TIMER=ctimer" "IMPL=pyspy"; do
  echo "py$v thread_cpu=${ms}ms $impl: $(./run1.sh $v churn-$v-$ms-${impl// /_} $impl RATE=100 WORKERS=churn:1 CHURN_MS=$ms CHURN_PAR=4 DUR=6 2>&1 | grep -E '  (churn|\[)' | tr -s ' ' | tr '\n' ' ')"
done; done; done
