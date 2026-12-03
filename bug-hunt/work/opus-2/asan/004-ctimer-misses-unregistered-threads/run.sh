#!/bin/bash
HERE=$(cd "$(dirname "$0")" && pwd)
D="sudo -n setpriv --reuid=1000 --regid=1000 --groups=$(id -G | tr ' ' ','),$(getent group docker | cut -d: -f3) env HOME=$HOME docker"
for img in ${IMAGES:-python:3.14.10-slim python:3.10.22-slim}; do
for cfg in "IMPL=Signal SIGNAL_TIMER=CTimer" "IMPL=Signal SIGNAL_TIMER=ITimer" "IMPL=PySpy"; do
  $D run --rm --cpus=3 $(for e in $cfg; do printf -- "-e %s " "$e"; done) -v $HERE:/repro:ro -v /home/user/signal-bug-hunt/artifacts/wheels-6efc471:/wheels:ro $img \
    sh -c 'pip install -q --root-user-action=ignore --no-index --find-links /wheels pyroscope-io 2>/dev/null; python /repro/repro.py' 2>&1 | grep -v Warn
done; done
