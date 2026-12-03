#!/bin/sh
python3 -m pip install -q --root-user-action=ignore --no-index --find-links /wheels pyroscope-io >/dev/null 2>&1 || exit 99
for mode in base prof; do
  bad=0
  for i in $(seq 1 ${N:-5}); do
    if [ $mode = base ]; then timeout 120 python3 /g/go.py ${SECS:-5} > /tmp/o 2>&1; else timeout 120 python3 /g/go.py ${SECS:-5} prof > /tmp/o 2>&1; fi
    rc=$?; if [ $rc -ne 0 ]; then bad=$((bad+1)); echo "  $mode run $i rc=$rc: $(grep -m1 -i 'fatal\|signal\|segm\|panic\|error' /tmp/o)"; cp /tmp/o /out/go-$TIMER-$mode-$i.log; fi
  done
  echo "SUMMARY $PYV $TIMER rate=$RATE $mode failed=$bad/${N:-5}"
done
