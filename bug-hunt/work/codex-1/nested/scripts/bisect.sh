#!/bin/bash
# bisect.sh KIND STACK_KB -> largest depth that passes 3/3 without profiler
K=$1; S=$2; lo=10; hi=${3:-20000}
ok() { for r in 1 2 3; do NOPROF=1 THREADS=1 timeout 30 python /s/stack.py $K $S $1 0.3 CTimer >/dev/null 2>&1 || return 1; done; }
while [ $((hi-lo)) -gt 1 ]; do m=$(((lo+hi)/2)); if ok $m; then lo=$m; else hi=$m; fi; done
echo "$K $S maxdepth=$lo"
