#!/bin/bash
# One command: ./repro.sh [PYVER] [RUNS]   (default 3.14, 1). CTimer Signal (RUNS times), then ITimer Signal and PySpy once.
set -e; D=$(cd "$(dirname "$0")" && pwd); V=${1:-3.14}; R=${2:-1}; OUT=$HOME/.cache/opus-1-registry/repro001-$V
cfgs=(); for i in $(seq $R); do cfgs+=("TIMER=CTimer IMPL=Signal"); done; cfgs+=("TIMER=ITimer IMPL=Signal" "TIMER=CTimer IMPL=PySpy")
i=0; for cfg in "${cfgs[@]}"; do i=$((i+1))
  n=$i-$(echo $cfg | tr ' =' '__'); SCRIPT=subthread.py "$D/run.sh" $V $OUT/$n $cfg | grep -v EXIT=0 || true
  echo "### $V $cfg (run $i)"; ~/.local/bin/python3.15 "$D/analyze.py" $OUT/$n -v | grep -v "^  upload"
done
