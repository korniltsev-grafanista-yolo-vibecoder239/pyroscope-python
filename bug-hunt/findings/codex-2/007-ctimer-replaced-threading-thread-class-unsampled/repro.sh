#!/bin/bash
# usage: repro.sh [PYVERS] [IMPL] [TIMER]
H=~/signal-bug-hunt/artifacts/harness; D=$(dirname $(realpath $0)); O=${OUT:-~/.cache/codex-2-fork/r004}
for v in ${1:-3.10 3.11 3.12 3.13 3.14}; do
  echo "### python $v impl=${2:-signal} timer=${3:-ctimer}"
  EXTRA_DOCKER_ARGS="-e SCEN=replace_class" PYRO_IMPL=${2:-signal} PYRO_TIMER=${3:-ctimer} $H/run.sh $v $O/$v-${2:-signal}-${3:-ctimer} $D/hooks.py 2>&1 | grep -E "Traceback|Error"
  python3 $D/check.py $O/$v-${2:-signal}-${3:-ctimer}/cap
done
