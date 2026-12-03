#!/bin/bash
# http.server.ThreadingHTTPServer (thread per request), 4 client processes (unprofiled) for 6 s, each request burns REQ_MS CPU.
set -u
cd "$(dirname "$0")"
export RUNS=${RUNS:-$PWD/runs}
for v in ${PYVERS:-3.12}; do for impl in signal pyspy; do for ms in 3 20; do
  echo "py$v $impl REQ_MS=$ms: $(SCRIPT=httpserver.py ./run1.sh $v http-$v-$impl-$ms IMPL=$impl REQ_MS=$ms 2>&1 | grep -E '  (handle|\[)' | tr -s ' ' | tr '\n' ' ') $(grep -o '"requests": [0-9]*' runs/http-$v-$impl-$ms/result.json)"
done; done; done
