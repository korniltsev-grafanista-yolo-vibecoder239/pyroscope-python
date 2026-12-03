#!/bin/sh
python3 -m pip install -q --root-user-action=ignore --no-index --find-links /wheels pyroscope-io >/dev/null 2>&1 || exit 99
for mode in base prof; do for i in 1 2 3; do
  if [ $mode = base ]; then NOPROF=1 timeout 120 python3 /h/forksd.py ${SECS:-20} 2>&1 | tail -n 4; else timeout 120 python3 /h/forksd.py ${SECS:-20} 2>&1 | tail -n 4; fi
  echo "== $mode run $i"
done; done
