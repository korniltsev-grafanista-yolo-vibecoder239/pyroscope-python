#!/bin/bash
# inside container: loop.sh N SECS MODES... -> prints results per run; full output of failures in /w/fail-*.log
N=$1; S=$2; shift 2
for m in "$@"; do for t in ${TIMERS:-CTimer ITimer}; do for i in $(seq $N); do
  out=$(timeout 120 python /s/${SCRIPT:-storm.py} $m $t $S 2>&1); rc=$?
  if [ $rc -ne 0 ] || echo "$out" | grep -q "ERROR: AddressSanitizer\|panicked\|Fatal"; then
    f=/w/fail-$m-$t-$i-$$.log; echo "$out" > $f; echo "FAIL rc=$rc $m $t run$i $f"
    echo "$out" | grep -E "ERROR: AddressSanitizer|^    #[0-9] |SUMMARY|panicked|Fatal" | head -24
  else echo "ok $m $t $(echo "$out"|tail -1)"; fi
done; done; done
