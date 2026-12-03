#!/bin/bash
# usage: repro.sh [PYVER=3.12] [TIMER=CTimer]; runs asan_exit.py (40 forks) and the no-fork control (40 runs)
# in the local ASAN image and classifies the ASAN logs. symbolize=0 so the reports finish before the child exits;
# frames are symbolized afterwards with llvm-symbolizer inside the same image.
V=${1:-3.12}; T=${2:-CTimer}; D=$(dirname $(realpath $0)); O=${OUT:-$HOME/.cache/codex-2-fork/r003}/$V-$T
rm -rf $O; mkdir -p $O/fork $O/nofork
DK="sudo -n setpriv --reuid=1000 --regid=1000 --groups=$(id -G | tr ' ' ','),$(getent group docker | cut -d: -f3) env HOME=$HOME PATH=$PATH docker"
$DK run --rm --network none --ulimit nofile=65536 -u $(id -u):$(id -g) -e HOME=/tmp -e TIMER=$T \
  -v $O:/out -v $HOME/signal-bug-hunt/artifacts/asan-$V:/wheel:ro -v $D:/w:ro pyroscope-python-asan:$V bash -c '
  python3 -m pip install -q --no-index --no-deps --target /tmp/site /wheel/*.whl 2>&1 | grep -v WARNING
  export PYTHONPATH=/tmp/site
  ASAN_OPTIONS=detect_leaks=0:handle_segv=0:handle_sigbus=0:symbolize=0:log_path=/out/fork/asan timeout 400 python3 /w/asan_exit.py
  for i in $(seq 1 40); do I=$i ASAN_OPTIONS=detect_leaks=0:handle_segv=0:handle_sigbus=0:symbolize=0:log_path=/out/nofork/asan timeout 60 python3 /w/asan_exit_nofork.py 2>/dev/null; done
  for f in /out/fork/asan.* /out/nofork/asan.*; do [ -f "$f" ] || continue
    grep -oE "\(([^ +()]+)\+0x[0-9a-f]+\)" "$f" | head -12 | tr -d "()" | while IFS=+ read mod off; do
      echo "    $off $(/usr/lib/llvm-22/bin/llvm-symbolizer --obj=$mod $off 2>/dev/null | head -1)"; done > "$f.sym"
  done'
for k in fork nofork; do
  n=$(ls $O/$k | grep -vc sym); u=0; r=0
  for f in $O/$k/asan.*[0-9]; do [ -f "$f" ] || continue
    grep -q "unwind_thread\|python_unwind" $f.sym && u=$((u+1)); grep -q "resolve_stack\|python_resolve" $f.sym && r=$((r+1)); done
  echo "$k: $n ASAN reports; in signal handler (python_unwind): $u; in deferred resolver (known F1): $r"
done
