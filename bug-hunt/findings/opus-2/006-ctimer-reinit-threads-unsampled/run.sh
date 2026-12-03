#!/bin/bash
# Usage: ./run.sh [3.12|3.10|3.11|3.13]   (default 3.12). Host only, no docker.
# Embeds CPython (python-build-standalone via uv) in a C launcher that runs Py_Initialize -> workload.py -> Py_FinalizeEx
# twice in one process. workload.py: configure(Signal, CTimer), main thread a->b->spin_main and a threading.Thread
# worker_entry->c->d->spin_worker, each ~2 s CPU, shutdown(). check.py compares decoded uploads with the known stacks.
set -u
V=${1:-3.12}; HERE=$(cd $(dirname $0) && pwd); A=${ARTIFACTS:-/home/user/signal-bug-hunt/artifacts}
WORK=${WORK:-$HOME/.cache/opus-2/envmatrix/002-run}; mkdir -p $WORK/res
export UV_PYTHON_INSTALL_DIR=${UV_PYTHON_INSTALL_DIR:-$HOME/.cache/opus-2/envmatrix/uvpy}
PYBIN=$(uv python find --managed-python "cpython-$V-linux-x86_64-gnu" 2>/dev/null || { uv python install --no-bin "cpython-$V-linux-x86_64-gnu" >/dev/null && uv python find --managed-python "cpython-$V-linux-x86_64-gnu"; })
P=$($PYBIN -c 'import sys; print(sys.base_prefix)'); t=cp${V/./}
[ -x $WORK/venv$V/bin/python ] || { $PYBIN -m venv $WORK/venv$V && $WORK/venv$V/bin/pip install -q --disable-pip-version-check $A/pyroscope_io-1.4.0-$t-$t-manylinux*.whl; }
gcc -O1 $HERE/embed.c -I$P/include/python$V -L$P/lib -lpython$V -Wl,-rpath,$P/lib -o $WORK/embed$V || exit 2
PORT=$(python3 -c 'import socket; s=socket.socket(); s.bind(("127.0.0.1",0)); print(s.getsockname()[1])')
python3 $HERE/ingest.py $PORT $WORK/ingest-$$ >/dev/null 2>&1 & SRV=$!; trap "kill $SRV" EXIT; sleep 0.5
EMBENV="PYTHONHOME=$P PYTHONPATH=$WORK/venv$V/lib/python$V/site-packages RES_DIR=$WORK/res SERVER=http://127.0.0.1:$PORT IMPL=Signal TIMER=${TIMER:-CTimer}"; TIMER=${TIMER:-CTimer}
echo "== hook check: is threading.Thread._set_native_id wrapped after configure() in each round?"
env $EMBENV $WORK/embed$V $HERE/hookcheck.py 2 2>&1 | grep -E "configure|round"
echo "== profile check (Python $V, $TIMER)"
env $EMBENV RUN_PREFIX=reinit$V-$$ timeout 120 $WORK/embed$V $HERE/workload.py 2 2>&1 | grep -E "round|returned|rror"
sleep 1; rc=0
for r in 0 1; do echo "-- round $r"; python3 $HERE/check.py $WORK/res/reinit$V-$$-r$r.json $WORK/ingest-$$ | grep -E "^\[|FAIL|PASS" || true
  python3 $HERE/check.py $WORK/res/reinit$V-$$-r$r.json $WORK/ingest-$$ >/dev/null || rc=1; done
exit $rc
