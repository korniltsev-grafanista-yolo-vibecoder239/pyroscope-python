#!/bin/bash
# 16 threads in hashlib.sha256 (GIL released) at sample_rate=2000 for 10 s, upload_interval=5, CTimer.
# TAIL=0: pyroscope.shutdown() right after the workers stop.  TAIL=3: sleep 3 s (idle) before shutdown.
# Needs >= ~8 idle cores so the producers outrun the drain (64 records per 10 ms).
set -u
cd "$(dirname "$0")"
export RUNS=${RUNS:-$PWD/runs}
V=${PYVER:-3.12}
for i in 1 2 3; do for tail in 0 3; do
  echo "== py$V run$i TAIL=$tail"
  ./run1.sh $V r$i-tail$tail TIMER=ctimer WORKERS=hash:16 RATE=2000 DUR=10 UPLOAD=5 TAIL=$tail 2>&1 | grep -E "upload \(|  (hash|\[)|ACCOUNTING"
done; done
