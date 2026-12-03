#!/bin/bash
# Foreign (ctypes pthread) threads that DO call threading.current_thread():
#  native_thread_dummy.py: one such thread -> sampled (control)
#  native_reuse.py: thread a then thread b sequentially (glibc reuses the pthread_t, so same threading ident)
set -u
cd "$(dirname "$0")"
export RUNS=${RUNS:-$PWD/runs}
for v in ${PYVERS:-3.10 3.11 3.12 3.13 3.14}; do
  echo "== py$v single foreign thread with current_thread(): $(SCRIPT=native_thread_dummy.py ./run1.sh $v nd-$v TIMER=ctimer DUR=5 2>&1 | grep -E '  (py|native)' | tr -s ' ' | tr '\n' ' ')"
  echo "== py$v sequential foreign threads a,b: $(SCRIPT=native_reuse.py ./run1.sh $v nr-$v 2>&1 | grep -E '  (a|b) ' | tr -s ' ' | tr '\n' ' ') $(grep -o 'idents.*' runs/nr-$v/stdout.txt)"
done
