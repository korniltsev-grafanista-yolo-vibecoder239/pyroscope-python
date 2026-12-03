#!/bin/bash
# drun.sh IMAGE WHEELDIR TIMER RATE SCEN SECS N TIMEOUT [OUTDIR]
HERE=$(cd "$(dirname "$0")" && pwd)
IMG=$1 WD=$2 T=$3 R=$4 S=$5 SECS=$6 N=$7 TO=$8 OUT=${9:-$HERE/../out}
mkdir -p $OUT
D="sudo -n setpriv --reuid=1000 --regid=1000 --groups=$(id -G | tr ' ' ','),$(getent group docker | cut -d: -f3) env HOME=$HOME PATH=$PATH docker"
$D run --rm --name codex1thr-$$-$RANDOM --cpus=4 --ulimit nofile=65536 --ulimit core=0 -e TIMER=$T -e RATE=$R -e PYV=$IMG -e NT=${NT:-300} -e NOPROF=${NOPROF:-} \
  -e ASAN_OPTIONS="detect_leaks=0:handle_segv=0:handle_sigbus=0" -e PYTHONDONTWRITEBYTECODE=1 \
  -v $HERE:/h:ro -v $WD:/wheels:ro -v $OUT:/out "$IMG" sh /h/loop.sh "$S" $SECS $N $TO
