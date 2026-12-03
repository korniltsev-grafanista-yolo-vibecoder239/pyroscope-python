#!/bin/bash
# repro.sh [OUTBASE]  -- runs tidreuse.py (CTimer, 100 Hz) for each case; prints victim CPU vs victim weight.
# Bug cases: "3.10 pre" and "dummy" on every version -> w_victim weight 0. Controls: "3.10 post", "3.11 pre".
D=$(cd "$(dirname "$0")" && pwd); O=${1:-$HOME/.cache/opus-1-reconfig/f001}
for c in "3.10 pre" "3.10 post" "3.11 pre" "3.10 dummy" "3.12 dummy" "3.14 dummy"; do
  set -- $c; "$D/run_tid.sh" $1 "$O/$1-$2" $2 > "$O-$1-$2.txt" 2>&1
  echo "== py $1 MODE=$2: $(grep -o "'stale_tid': [0-9]*\|'ident_reused': [A-Za-z]*" "$O-$1-$2.txt" | head -2 | tr '\n' ' ')"
  grep -v '^  0.0[0-5]0' "$O-$1-$2.txt" | grep '^  \|weight by'
done
