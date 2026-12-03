#!/bin/bash
# runs ASAN stress scenarios, one log per scenario/timer, summary line per run
cd $(dirname $0)
T=${TIMERS:-"CTimer ITimer"}
for t in $T; do for s in $SCENS; do
  L=logs/asan${TAG:-}-$s-$t.log
  SIGNAL_TIMER=$t TIMEOUT=240 stress/run.sh $s ${SECS:-8} > $L 2>&1; rc=$?
  echo "$s $t exit=$rc asan=$(grep -c 'ERROR: AddressSanitizer' $L) $(grep -m1 'ERROR: AddressSanitizer' $L | cut -c1-100) $(grep -m1 SUMMARY $L | cut -c1-200)"
done; done
