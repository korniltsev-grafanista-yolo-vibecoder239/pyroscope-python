#!/bin/bash
# One-command reproducer for 002 without any signal masking: thread churn alone.
# usage: repro_churn.sh [PYVER]   (default 3.12). Prints EINTR counts and signal.pause() results for none/ctimer/itimer.
V=${1:-3.12}; D=$(dirname "$(realpath "$0")")
for p in none signal-ctimer signal-itimer; do SCRIPT=churn.py timeout 60 "$D/run.sh" "$V" "$p" 100 2>&1 | head -1; done
for p in signal-itimer; do SCRIPT=churn.py timeout 60 "$D/run.sh" "$V" "$p" 1000 2>&1 | head -1 | sed 's/^/1000Hz /'; done
for p in none signal-ctimer signal-itimer signal-itimer signal-itimer; do SCRIPT=pause_churn.py timeout 30 "$D/run.sh" "$V" "$p" 2>&1 | head -1; done
