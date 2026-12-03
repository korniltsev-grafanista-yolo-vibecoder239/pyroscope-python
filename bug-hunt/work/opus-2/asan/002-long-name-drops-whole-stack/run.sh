#!/bin/bash
# Usage: run.sh [IMPL=Signal|PySpy] ; prints decoded profiles for name lengths 4096 and 4097 (release wheel, python:3.14.10-slim)
HERE=$(cd "$(dirname "$0")" && pwd)
D="sudo -n setpriv --reuid=1000 --regid=1000 --groups=$(id -G | tr ' ' ','),$(getent group docker | cut -d: -f3) env HOME=$HOME docker"
for impl in ${IMPL:-Signal PySpy}; do for len in 4096 4097; do echo "== $impl len=$len"
$D run --rm --cpus=2 -e IMPL=$impl -e LEN=$len -v $HERE:/repro:ro -v /home/user/signal-bug-hunt/artifacts/wheels-6efc471:/wheels:ro ${IMAGE:-python:3.14.10-slim} \
  sh -c 'pip install -q --root-user-action=ignore --no-index --find-links /wheels pyroscope-io 2>/dev/null; python /repro/longname.py' 2>&1 | grep -v Warn | head -3
done; done
