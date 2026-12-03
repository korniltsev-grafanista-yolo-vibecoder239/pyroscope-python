#!/bin/bash
# usage: repro.sh [PYVERS] [TIMERS] [IMPLS]; prints PASS/FAIL per combination.
H=~/signal-bug-hunt/artifacts/harness; D=$(dirname $(realpath $0)); O=${OUT:-~/.cache/codex-2-fork/r001}
for v in ${1:-3.10 3.11 3.12 3.13 3.14}; do for impl in ${3:-signal pyspy}; do for t in ${2:-ctimer itimer}; do
  [ $impl = pyspy ] && [ $t = itimer ] && continue
  echo "### python $v impl=$impl timer=$t"
  EXTRA_DOCKER_ARGS="-e LOG=1" PYRO_IMPL=$impl PYRO_TIMER=$t $H/run.sh $v $O/$v-$impl-$t $D/child_configure.py 2>&1 | grep -E "ERROR|configure returned|child status"
  python3 $D/check.py $O/$v-$impl-$t/cap
done; done; done
