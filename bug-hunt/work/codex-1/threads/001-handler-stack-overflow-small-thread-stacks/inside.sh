#!/bin/sh
# in container: find crash depth without profiler, then compare with profiler near that depth
pip install -q --root-user-action=ignore --no-index --find-links /wheels pyroscope-io >/dev/null 2>&1 || exit 99
S=${STK:-262144}
lo=10; hi=4000
while [ $((hi-lo)) -gt 1 ]; do mid=$(((lo+hi)/2)); SECS=0 python /h/stk.py $S $mid >/dev/null 2>&1 && lo=$mid || hi=$mid; done
echo "stack=$S max ok depth without profiler=$lo (fails at $hi: $(SECS=0 python /h/stk.py $S $hi 2>&1 | tail -n 1))"
for d in $((lo-0)) $((lo-1)) $((lo-2)) $((lo-4)) $((lo-8)) $((lo-16)); do
  b=0; p=0
  for i in 1 2 3 4 5; do SECS=1 python /h/stk.py $S $d >/dev/null 2>&1 || b=$((b+1)); SECS=1 python /h/stk.py $S $d prof > /tmp/l 2>&1 || { p=$((p+1)); tail -n 1 /tmp/l; }; done
  echo "depth=$d baseline_fail=$b/5 profiled_fail=$p/5"
done
