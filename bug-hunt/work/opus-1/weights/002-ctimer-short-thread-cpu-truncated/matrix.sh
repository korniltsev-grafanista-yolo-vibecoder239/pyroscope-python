#!/bin/bash
# matrix.sh NAME PYVER "ENV..." -> runs and prints analysis summary
R=${R:-$HOME/.cache/opus-1-weights/runs}
NAME=$1; PYVER=$2; shift 2
D=$(cd "$(dirname "$0")" && pwd)
"$D/run.sh" $PYVER $R/$NAME "$@" > $R/$NAME.log 2>&1 || true
mkdir -p $R/$NAME; cp $R/$NAME.log $R/$NAME/run.log 2>/dev/null
{ echo "### $NAME py$PYVER $*"; grep -v "^EXIT=0" $R/$NAME.log | tail -5; python3.15 "$D/analyze.py" $R/$NAME ${V:-}; } 2>&1
