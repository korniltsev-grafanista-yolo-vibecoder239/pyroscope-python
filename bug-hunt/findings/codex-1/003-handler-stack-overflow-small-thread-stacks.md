# 003 (threads sub-hunter 001) SIGPROF handler overflows the stack of threads near their stack limit (SIGSEGV in pyroscope_python_unwind::handler)

Severity: crash (low/medium: needs a thread running within roughly 6-12 KiB of its stack end, e.g. small
threading.stack_size() plus C-level recursion). Commit tested: main 6efc471, release manylinux wheels from
/home/user/signal-bug-hunt/artifacts/wheels-6efc471.

Affected: CPython 3.10, 3.11, 3.12, 3.13 with both CTimer (10000 Hz) and ITimer (1000 Hz, checked on 3.12).
Not affected: 3.14 (its stack-pointer based recursion guard raises RecursionError while a larger margin is
still free, so the handler always fits; 0/15 crashes at the deepest depth that still succeeds).

## Reproducer

001-handler-stack-overflow-small-thread-stacks/run.sh [VERSIONS] [TIMERS]   (default: 3.12.16, CTimer ITimer)
- docker image python:<ver>-slim, wheel mounted read-only and pip installed, --cpus=2.
- stk.py STACK DEPTH [prof]: threading.stack_size(256 KiB); a thread recurses DEPTH levels through
  list(map(rec, ...)) (Python -> C -> Python, so each level uses C stack) and burns CPU for 1 s at the bottom.
  With "prof" it first calls pyroscope.configure(cpu_implementation=Signal, signal_timer=TIMER, sample_rate=RATE).
- inside.sh bisects WITHOUT the profiler the deepest depth that survives, then runs depths just below it
  5x without and 5x with the profiler.

## Observed (5 runs each, baseline = same script without configure())

    3.12 CTimer 10 kHz: no-profiler max depth 348
      depth=346 baseline_fail=0/5 profiled_fail=5/5
      depth=344 baseline_fail=0/5 profiled_fail=5/5
      depth=340 baseline_fail=0/5 profiled_fail=5/5
      depth=332 baseline_fail=0/5 profiled_fail=0/5
    3.12 ITimer 1 kHz: depth=346/344/340 baseline 0/5, profiled 5/5; depth=332 0/5 and 0/5
    3.11 CTimer: depth=397..390 baseline 0/5, profiled 5/5; 382 0/5 and 0/5
    3.10 CTimer: depth=308..304 baseline 0/5, profiled 5/5; 300 0/5 and 0/5
    3.13 CTimer: depth=332..325 baseline 0/5, profiled 5/5
    3.14 CTimer: depth=174..172 (deepest without RecursionError) baseline 0/5, profiled 0/5

Profiled runs die with "Segmentation fault (core dumped)" (exit -11). gdb on 3.12 (DEP=340):

    Thread 6 "python" received signal SIGSEGV, Segmentation fault.
    #0  pyroscope_python_unwind::handler () from .../pyroscope/_native.cpython-312-x86_64-linux-gnu.so
    #1  _native::signal_sampler::signal_handler () from .../_native.cpython-312-x86_64-linux-gnu.so
    #2  <signal handler called>
    #3  _PyEval_EvalFrameDefault () from libpython3.12.so.1.0
    ... (recursion frames)
    rsp 0x7ffff5cfbe10   (about 3.5 KiB above the bottom of the 256 KiB thread stack)

Expected: a program that runs without the profiler keeps running with it; the signal handler should not need
several KiB of the interrupted thread's stack (or should run on an alternate stack / bail out).

## Root cause (verified by disassembly + gdb)

- rust/crates/python-unwind/src/lib.rs:105 `let mut frames = [Frame::default(); MAX_FRAMES];` puts
  256 x 16 B = 4 KiB on the stack of the interrupted thread; the release build does `sub $0x1000,%rsp` and a
  memset of 4 KiB at handler entry (pyroscope_python_unwind::handler), which is where it faults.
- The kernel's rt_sigframe with xsave state adds roughly 1-3 KiB more, so the handler needs about 6-12 KiB of
  free stack (8-16 recursion levels of ~750 B here).
- SIGPROF is installed without SA_ONSTACK (rust/crates/signal-timer/src/lib.rs:45, flags SA_SIGINFO|SA_RESTART)
  and no sigaltstack is set up for sampled threads, so the handler always runs on the interrupted stack.
- The stack overflow SIGSEGV is not a kindasafe read fault, so kindasafe chains it to the default action.

Reproducer dir in this findings folder: 003-handler-stack-overflow-small-thread-stacks/ (same files as the sub-hunter's 001-.../).
Related upstream issue (read-only check, not a duplicate): grafana/pyroscope-python#293 "Signal handler zeroes its 4 KiB frame buffer before looking
for a thread state" is about the wasted zeroing cost of the same buffer, not about the stack overflow crash.

## Coordinator verification (codex-1, 2026-12-03T04:42Z)
run.sh 3.12.16 CTimer (10 kHz): no-profiler max depth 348 (348/347 are flaky even without the profiler, 4/5 fail, so not counted);
depth 346/344/340: baseline 0/5 fail, profiled 5/5 SIGSEGV; depth 332: 0/5 and 0/5. Severity low: needs a thread within ~6 KiB of its stack end.
