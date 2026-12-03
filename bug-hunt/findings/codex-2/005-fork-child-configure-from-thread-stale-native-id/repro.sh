#!/bin/bash
# usage: repro.sh [PYVERS] [WHERE: thread|main] [IMPL] [TIMER]
H=~/signal-bug-hunt/artifacts/harness; D=$(dirname $(realpath $0)); O=${OUT:-~/.cache/codex-2-fork/r002}
for v in ${1:-3.10 3.11 3.12 3.13 3.14}; do for w in ${2:-thread main}; do
  echo "### python $v configure-from=$w impl=${3:-signal} timer=${4:-ctimer} parent_run=${PARENT_RUN:-}"
  EXTRA_DOCKER_ARGS="-e WHERE=$w -e PARENT_RUN=${PARENT_RUN:-}" PYRO_IMPL=${3:-signal} PYRO_TIMER=${4:-ctimer} $H/run.sh $v $O/$v-$w $D/cfg_thread.py 2>&1 | grep -E "child pid|WARN|ERROR"
  python3 $D/check.py $O/$v-$w/cap
done; done
