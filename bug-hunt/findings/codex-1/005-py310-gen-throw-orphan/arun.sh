#!/bin/bash
# usage: arun.sh PV TIMER SCRIPT NAME [DUR]  -> ASAN capture run + summary line
PV=$1; T=$2; S=$3; N=$4; DUR=${5:-30}; C=~/.cache/codex-1/frames; A=/home/user/signal-bug-hunt/artifacts
cd "$(dirname "$0")"
PYRO_RATE=${RATE:-5000} PYRO_TIMER=$T PYRO_UPLOAD=2 IMAGE=pyroscope-python-asan:$PV WHEEL=$(ls $A/asan-$PV/*.whl) \
  EXTRA_DOCKER_ARGS="-e CH_DUR=$DUR -e CH_THREADS=${THREADS:-2} -e RECLIMIT=${RECLIMIT:-6000} --cpus=3 --ulimit nofile=65536" timeout 600 ./runh.sh $PV $C/$N $S > $C/$N.log 2>&1
echo "$N: $(grep 'workload exit' $C/$N.log) | $(grep -m1 -o 'ERROR: AddressSanitizer: [a-z-]*' $C/$N.log) | $(grep -m1 '#0 ' $C/$N.log | grep -o 'in [a-z_:A-Z<>]*') | $(grep -m1 -o "'[a-z_]*' <== Memory" $C/$N.log) $(grep -m1 -A2 'freed by' $C/$N.log | tail -1 | grep -o 'in [_A-Za-z]* [^ ]*') | panic=$(grep -c panicked $C/$N.log)"
