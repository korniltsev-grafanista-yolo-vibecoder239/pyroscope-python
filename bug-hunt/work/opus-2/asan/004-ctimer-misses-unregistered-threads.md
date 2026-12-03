# 004 CTimer (the Linux default) never samples threads not started through threading.Thread (e.g. _thread.start_new_thread)

Severity: missing-profile (complete: such threads get zero samples, and no drop counter shows it).
Affected: Signal + SignalTimer.CTimer (default signal_timer on Linux, python/pyroscope/__init__.py:40); CPython 3.14.10 and
3.10.22 tested (release manylinux wheels). ITimer and PySpy sample the same thread. Commit tested: 6efc471. Reproduced 3/3 (3.14.10, 3.10.22 in run1.out; 3.12.16 in run2.out).
Likely also affects threads created natively by C extensions that call into Python via PyGILState_Ensure (not tested).

## Reproducer

    cd 004-ctimer-misses-unregistered-threads && ./run.sh       # python:3.14.10-slim and python:3.10.22-slim, artifacts/wheels-6efc471

repro.py burns 2 s of thread CPU in a threading.Thread and 2 s in a thread started with _thread.start_new_thread, then sums the
decoded pprof weight of the complete stacks ending in via_threading;burn[...] and via_low_level;burn[...].

## Observed

    3.14.10 Signal CTimer  threading_thread thread_cpu=2.00s sampled=1.99s
    3.14.10 Signal CTimer  low_level_thread thread_cpu=2.00s sampled=0.00s     <-- no sample at all
    3.14.10 Signal ITimer  low_level_thread thread_cpu=2.00s sampled=1.14s     (ITimer gets ~70% of ticks on this host, see notes)
    3.14.10 PySpy          low_level_thread thread_cpu=2.00s sampled=1.85s     stack: via_low_level;burn
    3.10.22 Signal CTimer  low_level_thread thread_cpu=2.00s sampled=0.00s
    3.10.22 Signal ITimer  low_level_thread sampled=1.18s ; PySpy sampled=1.94s

Expected: the low-level thread's 2 s of CPU shows up (as with ITimer / PySpy), or at least the limitation is documented
for users. Today it is only stated in Rust docs (rust/src/signal_sampler.rs:46-50 "A thread is sampled only after
[thread_created] was called"); README/configure() docstrings say nothing.

## Root cause

CTimer arms one timer_create(CLOCK_THREAD_CPUTIME of tid) per registered thread (rust/crates/signal-timer/src/lib.rs:156-170).
Registration happens only from Python hooks wrapped around threading.Thread._set_native_id/_delete/_bootstrap_inner
(python/pyroscope/__init__.py:202-252, installed by rust/src/signal_backend.rs threads::install/attach). _thread.start_new_thread
and native threads never pass through threading.Thread, so no timer exists for them.

## Variant: threading.Thread started inside a subinterpreter (3.14 concurrent.interpreters)

    docker run ... -e SIGNAL_TIMER=CTimer|ITimer python:3.14.10-slim ... python /repro/repro_subinterp.py   (see run.sh for the docker wrapper)

    python=3.14.10 timer=CTimer subinterpreter thread burned 2.00s, sampled=0.00s
    python=3.14.10 timer=ITimer subinterpreter thread burned 2.00s, sampled=1.55s
      Thread._bootstrap;Thread._bootstrap_inner;Thread.run;subinterp_burn

Each subinterpreter imports its own threading module, which never gets the _install_stack_threads hooks, so even ordinary
threading.Thread threads there are invisible to CTimer. (1/1 run.)
