#!/bin/bash
# calib.sh PYTHON KIND STACK_KB LO HI : binary search the largest DEPTH where IMPL=none passes 3/3 runs (ITER iterations)
PY=$1; K=$2; S=$3; LO=$4; HI=$5; T=$(dirname $(readlink -f $0))
pass() { for i in 1 2 3; do IMPL=none KIND=$K STACK_KB=$S DEPTH=$1 ITER=${ITER:-50} timeout 60 $PY $T/stackprobe.py >/tmp/calib.$$ 2>&1 || return 1; grep -q "'ok': 0" /tmp/calib.$$ && return 1; done; return 0; }
while [ $((HI-LO)) -gt 1 ]; do M=$(((LO+HI)/2)); if pass $M; then LO=$M; else HI=$M; fi; done
rm -f /tmp/calib.$$; echo $LO
