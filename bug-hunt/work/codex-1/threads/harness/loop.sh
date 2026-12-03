#!/bin/sh
# inside container: loop.sh SCEN SECS N TIMEOUT
if ! python3 -m pip install -q --root-user-action=ignore --no-index --find-links /wheels pyroscope-io >/dev/null 2>&1; then
  python3 -m pip install -q --no-index --no-deps --target /tmp/site /wheels/*.whl || { echo "pip failed"; exit 99; }
  export PYTHONPATH=/tmp/site
fi
SECS=$2; N=$3; TO=$4
for S in $1; do
i=0; bad=0
while [ $i -lt $N ]; do
  timeout -s ABRT $TO python3 /h/s.py $S $SECS > /out/$S-$TIMER-$i.log 2>&1; rc=$?
  case "$S:$rc" in exit_raise:1) rc=0;; esac
  if [ $rc -ne 0 ] || grep -q 'AddressSanitizer\|panicked\|Fatal Python' /out/$S-$TIMER-$i.log; then bad=$((bad+1)); echo "RUN $i rc=$rc $(grep -m1 'AddressSanitizer\|panicked\|Fatal Python\|Segmentation\|CHILD' /out/$S-$TIMER-$i.log)"; else rm -f /out/$S-$TIMER-$i.log; fi
  i=$((i+1))
done
echo "SUMMARY $S $TIMER $PYV bad=$bad/$N"
done
