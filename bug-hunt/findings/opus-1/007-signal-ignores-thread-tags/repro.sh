#!/bin/bash
# One command: ./repro.sh [PYVER]. Same workload with Signal and PySpy; prints every decoded sample with its labels.
D=$(cd "$(dirname "$0")" && pwd); V=${1:-3.12}; OUT=$HOME/.cache/opus-1-weights/repro004
for i in Signal PySpy; do echo "### $i"; SCRIPT=tags.py "$D/run.sh" $V $OUT/$i IMPL=$i
  python3.15 ~/signal-bug-hunt/artifacts/harness-weights/decode.py $OUT/$i/uploads; done
