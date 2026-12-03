# 004 (threads sub-hunter 002) Signal profiler crashes any process running Go code (cgo / Go c-shared library): SIGPROF handler writes ~4 KiB+ below small goroutine stacks

Severity: crash (high for affected apps: 4/4 runs abort within seconds, also at the default 100 Hz with the
Linux-default CTimer). Python 3.10, 3.12, 3.13, 3.14 confirmed; CTimer (100, 1000, 10000 Hz) and ITimer (1000 Hz).
Commit tested: main 6efc471, release manylinux wheels /home/user/signal-bug-hunt/artifacts/wheels-6efc471.
Same root cause as codex-1 003 (sub-hunter 001) (handler stack usage on the interrupted stack, no SA_ONSTACK), but a much more common trigger:
goroutine stacks start at 4-8 KiB, have no guard page, and Go documents that non-Go signal handlers must use
SA_ONSTACK (https://pkg.go.dev/os/signal, "Go programs that use cgo or SWIG").

## Reproducer

002-go-cgo-goroutine-stack-corruption/run.sh [PY_VERSION] [TIMER] [RATE] [SHALLOW]   (defaults 3.12.16 CTimer 100 1)
- lib.go / go.mod: Go c-shared library (built by run.sh with the host go toolchain, go1.27.4 here; prebuilt libwork.so
  included). Shallow(n) burns CPU in a tight Go loop on the calling thread; Work(n, g) also spawns goroutines.
- go.py: 4 Python threading.Thread workers call lib.Shallow (ctypes) in a loop for SECS seconds; with "prof" it first
  calls pyroscope.configure(cpu_implementation=Signal, signal_timer=TIMER, sample_rate=RATE).
- goloop.sh: 4 runs without the profiler, then 4 runs with it, inside python:<ver>-slim.
- ITimer variant: run.sh 3.12.16 ITimer 1000 ""  (Work() with goroutines; ITimer interrupts Go's own threads).

## Observed

    3.12 CTimer 100 Hz   base failed=0/4   prof failed=4/4  (rc=134)
    3.12 CTimer 1000 Hz  base failed=0/4   prof failed=4/4
    3.12 CTimer 10 kHz   base failed=0/4   prof failed=4/4
    3.13 CTimer 100 Hz   base failed=0/4   prof failed=4/4
    3.12 ITimer 1000 Hz (Work, goroutines)  base 0/4  prof 4/4
    3.14 ITimer 1000 Hz (Work, goroutines)  base 0/4  prof 4/4 (3x Go abort, 1x "Fatal Python error: Segmentation fault")
    3.10 CTimer 100 Hz   base failed=0/4   prof failed=4/4  (run-3.10-ctimer-100.log)
    3.14 CTimer 100 Hz   base failed=0/4   prof failed=4/4  (run-3.14-ctimer-100.log)

    configured True
    runtime: g19: frame.sp=0x14553ba16e28 top=0x14553ba16fe0
            stack=[0x14553ba16000-0x14553ba17000
    fatal error: traceback did not unwind completely
    runtime stack: runtime.throw ... runtime.(*unwinder).finishInternal ... (or runtime.copystack/newstack/morestack)
    goroutine 19 gp=0x14553ba043c0 m=7 mp=0x14553ba00008 [running, locked to thread]:

The goroutine's whole stack is 4 KiB (stack=[...16000-...17000]); the Go runtime finds its frames overwritten.
Expected: the profiler must not corrupt memory of threads it interrupts; at worst it should skip samples in Go code.

## Root cause (verified for the handler frame size; corruption mechanism is the standard Go/SA_ONSTACK rule)

- SIGPROF is installed with SA_SIGINFO|SA_RESTART only (rust/crates/signal-timer/src/lib.rs:45), so it runs on
  whatever stack the thread is using, including goroutine stacks (cgo callbacks run Go code on a goroutine stack of
  the calling Python thread; ITimer also hits Go's own threads).
- rust/crates/python-unwind/src/lib.rs:105 allocates and memsets a 4 KiB frames array at handler entry
  (`sub $0x1000,%rsp` in pyroscope_python_unwind::handler), before the thread state is even checked, plus the kernel
  signal frame. A goroutine stack has only ~1 KiB guaranteed below SP, so this writes into the neighbouring goroutine
  stack / Go heap.
- Go threads (and Go-on-C-thread callbacks) have a sigaltstack (gsignal), so SA_ONSTACK would make the handler
  run on it; reducing the on-stack buffer alone would not be enough for the kernel sigframe.

Reproducer dir in this findings folder: 004-go-cgo-goroutine-stack-corruption/ (same files as the sub-hunter's 002-.../).
Dedup note: shares the root cause with codex-1 003 (handler runs on the interrupted stack with a 4 KiB on-stack buffer, no SA_ONSTACK),
but the trigger is ordinary (any Go c-shared/cgo library called from Python) and the impact is much higher (abort within seconds at the default 100 Hz).

## Coordinator verification (codex-1, 2026-12-03T04:48Z)
run.sh 3.12.16 CTimer 100 1: baseline without profiler 0/4 failed; with Signal profiler 4/4 rc=134 "fatal error: traceback did not unwind completely".
