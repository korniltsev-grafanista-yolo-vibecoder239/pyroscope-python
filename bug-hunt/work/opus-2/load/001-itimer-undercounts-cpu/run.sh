#!/bin/bash
# Compares CTimer vs ITimer CPU weight for one pure-Python busy thread for 5 s, at several sample rates.
# Expected: profiled CPU seconds ~= measured thread CPU seconds (ratio ~1.0) for both timers.
set -u
cd "$(dirname "$0")"
export RUNS=${RUNS:-$PWD/runs}
for v in ${PYVERS:-3.12 3.14}; do for t in ctimer itimer; do for r in 100 1000 5000 10000; do
  echo "py$v $t rate=$r: $(./run1.sh $v $v-$t-$r RATE=$r TIMER=$t WORKERS=py:1 DUR=5 2>&1 | grep '  py ')"
done; done; done
echo "--- kernel-level check without pyroscope (host gcc): SIGPROF deliveries vs thread CPU * rate"
gcc -O1 -pthread itimer_kernel_check.c -o /tmp/itimer_kernel_check 2>/dev/null && for r in 100 1000 5000 10000; do /tmp/itimer_kernel_check $r 1; done
echo "--- same check with a process-wide timer_create(CLOCK_PROCESS_CPUTIME_ID) timer counting si_overrun"
gcc -O1 -pthread process_cputime_timer_check.c -o /tmp/process_cputime_timer_check -lrt 2>/dev/null && for r in 100 1000 10000; do /tmp/process_cputime_timer_check $r; done
