# 011 Signal profiler SIGSEGVs threads that run close to their stack limit, where a normal signal handler survives (handler needs ~4 KiB more stack, no sigaltstack)

Severity: crash (SIGSEGV, exit 139).
Affected: Signal + SignalTimer.CTimer and ITimer, CPython 3.10 and 3.12 confirmed (3.11/3.13 and alpine/musl not
completed before the deadline; one alpine 3.12 run got through calibration (depth 443) and the no-profiler control).
Not affected: 3.14, whose stack-bound recursion check (pthread stack limits with a margin) raises RecursionError
before the thread gets close enough to the limit. The default PySpy implementation is not affected.
Commit tested: main 6efc471; manylinux wheels from /home/user/signal-bug-hunt/artifacts, python-build-standalone
venvs (~/.cache/opus-2/envmatrix/venv-pbs3.1X).

## Reproducer

    /home/user/signal-bug-hunt/work/opus-2/envmatrix/011-signal-handler-stack-overflow-small-thread-stacks/run.sh [PYTHON]
    # default PYTHON = ~/.cache/opus-2/envmatrix/venv-pbs3.12/bin/python; KIND=json STACK_KB=64 RATE=5000

stackprobe.py starts one threading thread with threading.stack_size(64 KiB). The thread calls json.dumps of a list
nested DEPTH deep in a loop for 3 s (C recursion in the json encoder, roughly 100 B of C stack per level). run.sh:
1. Calibrates DEPTH: the deepest nesting that survives 3/3 runs while ITIMER_PROF fires at 5000 Hz with CPython's own
   SIGPROF handler (signal.signal). This is the fair "the thread can take signals at this depth" control.
2. At that same DEPTH, runs 5 times each: no profiler; PySpy; CPython handler; a minimal counting C handler
   (counthandler.c via ctypes, sigaction + setitimer, prints its delivery count); Signal+CTimer; Signal+ITimer
   (sample_rate 5000).

## Observed (run-output-3.12.txt, run-output-3.10.txt, run-output-3.14.txt)

    3.12, calibrated depth 584 (64 KiB thread)
      no profiler        crashed 0/5   result {'ok': 69229, 'rec': 0}
      PySpy              crashed 0/5
      CPython handler    crashed 0/5
      minimal C handler  crashed 0/5   1860 SIGPROF deliveries handled on the deep thread
      Signal + CTimer    crashed 5/5   (SIGSEGV, exit 139, no output)
      Signal + ITimer    crashed 5/5
    3.10, calibrated depth 341: same picture (controls 0/5, C handler 1757 deliveries; Signal CTimer 5/5, ITimer 5/5)
    3.14: json raises RecursionError before the stack is close to full; nothing crashes (Signal 0/5)

Earlier manual runs on 3.12 locate the band: the CPython-handler control passes at depth <= 580 and crashes at >= 600
(any signal frame overflows there). Signal passes at <= 540 and crashes at >= 550 (5/5 each). In the 550-580 band an
ordinary signal handler is fine but the Signal profiler kills the process. That is ~30-40 levels of ~106 B
(64 KiB / 618 levels), i.e. roughly 3-4 KiB of extra handler stack. 3.10 plain Python recursion (pyrec, C stack per
Python call) also crashes 5/5 under Signal at the no-profiler-calibrated depth (not re-run with the fair control).
Total: Signal crashed in every run at a depth where the controls passed (3.12: 5+5+15 runs, 3.10: 10 runs).

## Root cause

- The SIGPROF handler runs on the interrupted thread's own stack. signal-timer installs it with
  SA_SIGINFO | SA_RESTART only (rust/crates/signal-timer/src/lib.rs:45), with no SA_ONSTACK and no sigaltstack.
- python_unwind::handler allocates `[Frame::default(); MAX_FRAMES]` = 256 * 16 B = 4 KiB on that stack
  (rust/crates/python-unwind/src/lib.rs:105), on top of the kernel signal frame, the kindasafe and unwinder frames and
  the ring buffer push. A minimal handler needs only the kernel frame.
- So a thread that is within ~4 KiB of its guard page (small thread stacks: threading.stack_size, musl's 128 KiB default
  for pthreads created by C extensions, deep C recursion in json/repr/pickle/sorted callbacks) crashes as soon as a
  sample lands there. At 5000 Hz that is immediate; at 100 Hz it is a matter of time.
  (Mechanism from reading the code plus the measured ~3-4 KiB band; not verified with a debugger.)

## Expected

Profiling should not make a thread that survives normal signal delivery crash: run the handler on a per-thread
sigaltstack (SA_ONSTACK; CTimer threads are registered anyway), or avoid the 4 KiB stack buffer (e.g. write frames
directly into the ring buffer slot), or check the remaining stack before unwinding.

## Caveat

The band is narrow: the thread must already be within a few KiB of its stack limit. Any signal handler needs some
stack, so a thread at the very edge dies with every handler. This report is about the ~4 KiB the profiler adds on top.

Note: run.sh got a SKIP_C=1 option (skips the gcc-built C-handler control, for images without gcc) after the
recorded runs; run-output-3.1X.txt were produced by the version before that edit, which had the same steps.

## Coordinator verification (opus-2, 2026-12-03T05:22Z)
run.sh calibration on pbs 3.12 (host venv ~/.cache/opus-2/envmatrix/venv-pbs3.12) reproduced the calibrated depth 584; the full
5x6 comparison exceeded the coordinator's time budget, so the comparison was re-run by hand at depth 584 (64 KiB thread,
json kind, 5000 Hz, 3 s), 3 runs each (run-output-verify-manual-3.12.txt):
    no profiler 0/3 failed ; CPython SIGPROF handler (pysignal) 0/3 failed
    Signal + CTimer 3/3 SIGSEGV (rc 139) ; Signal + ITimer 3/3 SIGSEGV (rc 139)
The minimal C handler control (csignal) was not re-run by the coordinator; the sub-hunter's run shows it handling 1860 deliveries
on the deep thread with 0/5 crashes. Severity: crash, but only for threads already within ~4 KiB of their stack limit.
