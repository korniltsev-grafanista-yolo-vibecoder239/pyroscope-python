<!-- opus-1 finding 019-ctimer-threads-started-in-subinterpreters-never-sampled, promoted from ~/signal-bug-hunt/work/opus-1/registry/001-subinterp-threads-unregistered (found by subagent opus-1-registry) -->

# 001 CTimer never samples threading.Thread threads started inside a subinterpreter (their CPU vanishes, no drop marker)

Severity: missing-profile (medium; only affects apps using subinterpreters, e.g. 3.14 concurrent.interpreters code that starts threads).
Python: 3.12, 3.13, 3.14 reproduced (3.10/3.11 private subinterpreter API forbids threads, not testable from pure Python).
Timer: CTimer only. ITimer samples the same thread (with the host's known ITimer undercount). PySpy sees no subinterpreter code at all (it is not a parity reference here).
Commit tested: main 6efc471, wheels ~/signal-bug-hunt/artifacts/wheels-6efc471/ (manylinux x86_64).

## Reproduce

    ~/signal-bug-hunt/findings/opus-1/019-ctimer-threads-started-in-subinterpreters-never-sampled/repro.sh 3.14 3   # also 3.12, 3.13

repro.sh runs subthread.py in docker python:3.X-slim (--network none) with the wheel and the capture server from
~/signal-bug-hunt/artifacts/harness-weights, then analyze.py decodes the uploads and compares the profile weight of every
uniquely named worker function with the time.thread_time() CPU measured inside that thread. Runs: CTimer Signal RUNS
times, then ITimer Signal and PySpy once each.

Workload (sample_rate=100): after configure(), (1) a threading.Thread in the main interpreter burns 1 s (w_main_thread),
(2) a subinterpreter (concurrent.interpreters on 3.14, _interpreters/_xxsubinterpreters legacy config on 3.12/3.13) starts a
threading.Thread that burns 1 s (w_sub_thread) and joins it, (3) the subinterpreter code then burns 1 s on the calling
main-interpreter OS thread (w_sub_caller).

## Observed (3.14 CTimer, same shape in 9/9 CTimer runs on 3.12/3.13/3.14)

    worker              cpu_s  profile_s   ratio
    w_main_thread       1.000      0.990   0.990
    w_sub_caller        1.000      0.990   0.990
    w_sub_thread        0.999      0.000   0.000
    complete stacks:
       0.990 Thread._bootstrap:threading.py;Thread._bootstrap_inner:threading.py;Thread.run:threading.py;w_main_thread:subthread.py;burn:subthread.py
       0.990 <module>:<script>;w_sub_caller:<script>;burn:<script>
       0.020 [dropped: resolve_error]            (subinterpreter create/close, already opus-1/011)

No stack containing w_sub_thread at all, and no [dropped] marker for its ~1 s of CPU (profile total 0.65 of thread CPU).

## Expected (shape seen with ITimer on 3.14, which samples every thread)

       0.650 Thread._bootstrap;Thread._bootstrap_inner;Thread.run;w_main_thread;burn
       0.650 Thread._bootstrap;Thread._bootstrap_inner;Thread.run;w_sub_thread;burn     <- present with ITimer
       0.600 <module>;w_sub_caller;burn
i.e. with CTimer about 0.99 s for Thread._bootstrap;Thread._bootstrap_inner;Thread.run;w_sub_thread;burn (each worker ~1/3 of the weight).
ITimer numbers are ~0.6 of CPU on this host for every workload (known host kernel ITimer undercount, not part of this finding).

## Root cause

CTimer arms only threads passed to signal_backend::threads::register_thread, which is called from the Thread._set_native_id
wrapper that python/pyroscope/__init__.py:_install_stack_threads (lines 202-240) monkey-patches into the threading module
imported by rust/src/signal_backend.rs threads::install (py.import("threading") in the main interpreter, ~line 230).
Every subinterpreter has its own threading module instance (own Thread class), which is never patched, so threads started
there never call register_thread and never get a CTimer (rust/crates/signal-timer/src/lib.rs:157 thread_created). The
unwinder itself handles them: ITimer produces complete stacks for w_sub_thread. Related but distinct: opus-1/001
(threads not created by threading.Thread), opus-1/011 (subinterpreter samples on the main thread).

## Coordinator verification (opus-1)

Re-ran repro.sh 3.14 1 at ~04:55Z: CTimer w_sub_thread 0.952 s CPU -> 0.000 s weight (no stack at all), w_main_thread and w_sub_caller 0.99 each; ITimer shows all three (0.60-0.61 each, host ITimer baseline); PySpy sees no subinterpreter code at all. Reproduced 1/1 by coordinator (subagent 9/9 on 3.12-3.14). Distinct from 001: the thread IS a threading.Thread, but the subinterpreter's own threading module is never patched by the SDK hooks.

Commit tested: main 6efc471 (wheels ~/signal-bug-hunt/artifacts/wheels-6efc471). Reproducer scripts: ~/signal-bug-hunt/findings/opus-1/019-ctimer-threads-started-in-subinterpreters-never-sampled/.
