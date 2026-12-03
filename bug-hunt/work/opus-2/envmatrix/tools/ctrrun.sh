#!/bin/bash
# ctrrun.sh IMAGE WHEEL_GLOB RUN_ID TIMER [extra env...]: run workload in container (host network, ingest on 4041), then check.
IMG=$1; WG=$2; RUN=$3; TIMER=$4; shift 4
T=$(dirname $(readlink -f $0)); C=~/.cache/opus-2/envmatrix; A=/home/user/signal-bug-hunt/artifacts
ENVS=(); for e in "$@"; do ENVS+=(-e "$e"); done
$T/../docker.sh run --rm --network host -v $T:/t:ro -v $A:/w:ro -v $C/res:/r "${ENVS[@]}" \
  -e RUN_ID=$RUN -e IMPL=${IMPL:-Signal} -e TIMER=$TIMER -e OUT_JSON=/r/$RUN.json -e SERVER=http://127.0.0.1:4041 \
  $IMG sh -c "pip install -q --root-user-action=ignore --disable-pip-version-check /w/$WG >/dev/null 2>&1 || pip install --root-user-action=ignore /w/$WG; timeout 60 python /t/workload.py; echo exit=\$?"
sleep 0.5
~/.local/bin/python3.15 $T/check.py $C/res/$RUN.json $C/ingest
