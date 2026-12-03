#!/bin/bash
# python:3.10.22-slim (bug) and python:3.11.18-slim (control: _delete hook cleans up), REUSE=1 and REUSE=0 (control)
HERE=$(cd "$(dirname "$0")" && pwd)
D="sudo -n setpriv --reuid=1000 --regid=1000 --groups=$(id -G | tr ' ' ','),$(getent group docker | cut -d: -f3) env HOME=$HOME docker"
for img in ${IMAGES:-python:3.10.22-slim python:3.11.18-slim}; do for reuse in 1 0; do
  $D run --rm --cpus=2 --privileged -e REUSE=$reuse -v $HERE:/repro:ro -v /home/user/signal-bug-hunt/artifacts/wheels-6efc471:/wheels:ro $img \
    sh -c 'pip install -q --root-user-action=ignore --no-index --find-links /wheels pyroscope-io 2>/dev/null; python /repro/repro.py' 2>&1 | grep -v Warn
done; done
