#!/bin/bash
# usage: run.sh [PYVER...] (default: 3.12 3.13). Signal CTimer; set PYRO_IMPL=pyspy or PYRO_TIMER=itimer to compare.
D=$(cd "$(dirname "$0")" && pwd); O=${OUT:-$HOME/.cache/opus-1-interplay/repro005}; mkdir -p $O
for V in ${@:-3.12 3.13}; do
  ~/signal-bug-hunt/artifacts/harness/run.sh $V $O/$V $D/dum2.py > $O/$V.log 2>&1
  echo "== $V"; grep fn= $O/$V.log; sed -n '/== totals/,$p' $O/$V/decoded.txt | grep -v '== totals' | cut -c1-140
done
