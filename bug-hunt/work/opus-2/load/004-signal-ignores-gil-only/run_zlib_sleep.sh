#!/bin/bash
# gil_only=True with 4 threads: pure Python (GIL holder), hashlib.sha256(8 MiB) and zlib.compress(4 MiB) (both release
# the GIL, on CPU), time.sleep(0.05) loop (off CPU). Then configure(oncpu=False) with Signal.
set -u
cd "$(dirname "$0")"
export RUNS=${RUNS:-$PWD/runs}
for v in ${PYVERS:-3.12 3.14}; do for impl in "IMPL=signal TIMER=ctimer" "IMPL=signal TIMER=itimer" "IMPL=pyspy"; do
  echo "py$v $impl gil_only=1: $(./run1.sh $v gz-$v-${impl// /_} $impl GIL_ONLY=1 RATE=100 WORKERS=py:1,hash:1,zlib:1,sleep:1 DUR=6 2>&1 | grep -E '  (py|hash|zlib|sleep|\[)' | tr -s ' ' | tr '\n' ' ')"
done; done
for log in 0 1; do echo "== Signal oncpu=False, enable_logging=$log"; SCRIPT=oncpu.py ./run1.sh 3.12 oncpu-$log LOG=$log >/dev/null 2>&1; grep -v -e TRACE -e ResourceWarning -e json.dump runs/oncpu-$log/stdout.txt | cut -c1-200; echo "uploads: $(ls runs/oncpu-$log/uploads | wc -l)"; done
