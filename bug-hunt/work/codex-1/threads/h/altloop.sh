#!/bin/sh
python3 -m pip install -q --root-user-action=ignore --no-index --find-links /wheels pyroscope-io >/dev/null 2>&1 || exit 99
for mode in base prof; do bad=0; for i in 1 2 3 4; do
  if [ $mode = base ]; then timeout 60 python3 /h/alt.py 5 > /tmp/o 2>&1; else timeout 60 python3 /h/alt.py 5 prof > /tmp/o 2>&1; fi
  rc=$?; [ $rc -ne 0 ] && { bad=$((bad+1)); echo "  $mode $i rc=$rc $(grep -m1 -i 'fatal\|segm\|error' /tmp/o)"; }
done; echo "SUMMARY $mode failed=$bad/4"; done
