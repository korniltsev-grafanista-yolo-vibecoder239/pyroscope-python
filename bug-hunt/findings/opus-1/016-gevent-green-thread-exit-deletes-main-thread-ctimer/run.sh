#!/bin/bash
# usage: run.sh [PYVER...] (default 3.12). Needs the gevent/greenlet/zope wheels in ~/.cache/opus-1-interplay/pkgs
# (downloaded with: python3 -m pip download --only-binary=:all: --python-version 3.X --platform manylinux_2_28_x86_64
#  --platform manylinux2014_x86_64 --platform manylinux_2_17_x86_64 -d ~/.cache/opus-1-interplay/pkgs gevent).
set -u
D=$(cd "$(dirname "$0")" && pwd); O=${OUT:-$HOME/.cache/opus-1-interplay/repro002}; mkdir -p $O
H=$HOME/signal-bug-hunt/artifacts/harness; P="-v $HOME/.cache/opus-1-interplay/pkgs:/pkgs:ro"
for V in ${@:-3.12}; do
  for cfg in "1 ctimer signal" "0 ctimer signal" "1 itimer signal" "1 ctimer pyspy"; do
    set -- $cfg; n=$V-patch$1-$2-$3
    PYRO_IMPL=$3 PYRO_TIMER=$2 EXTRA_DOCKER_ARGS="$P -e PATCH=$1" $H/run.sh $V $O/$n $D/gev2.py > $O/$n.log 2>&1
    echo "== $V gevent_patch=$1 impl=$3 timer=$2 ($(grep 'green thread' $O/$n.log))"
    sed -n '/== totals/,$p' $O/$n/decoded.txt | grep -v '== totals' | cut -c1-160 | head -6
  done
done
