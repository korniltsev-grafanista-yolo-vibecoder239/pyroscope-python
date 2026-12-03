#!/bin/bash
# usage: run.sh MODE PYVER CFG...  (CFG: ctimer itimer pyspy). Output in ~/.cache/opus-1-diffapps/out/MODE-PYVER-CFG
D=$(cd "$(dirname "$0")" && pwd); H=$HOME/signal-bug-hunt/artifacts/harness
M=$1; V=$2; shift 2
for c in ${@:-ctimer itimer pyspy}; do
  impl=signal; t=$c; [ $c = pyspy ] && { impl=pyspy; t=ctimer; }
  O=$HOME/.cache/opus-1-diffapps/out/$M-$V-$c${SUF:-}; mkdir -p $O
  PYRO_IMPL=$impl PYRO_TIMER=$t PYRO_UPLOAD=${PYRO_UPLOAD:-10} EXTRA_DOCKER_ARGS="-v $HOME/.cache/opus-1-diffapps/pkgs:/pkgs:ro -e WL_DUR=${WL_DUR:-4}" $H/run.sh $V $O $D/wl.py $M > $O.log 2>&1 &
done
wait
