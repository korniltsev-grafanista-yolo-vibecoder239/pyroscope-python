# 002 CTimer (Linux default) never samples Python code on threads not created by threading.Thread

Severity: missing-profile (silent: no samples and no [dropped: ...] marker).
Affected: SignalTimer.CTimer (the Linux default signal_timer), Python 3.10, 3.11, 3.12, 3.13, 3.14 tested (mechanism is version-independent).
Not affected: SignalTimer.ITimer, PySpy.
Commit tested: main 6efc471. Wheel: artifacts/pyroscope_io-1.4.0-cp3XX-*-manylinux2014_x86_64.whl. Images python:3.10.22-slim, 3.12.16-slim, 3.14.10-slim.

## Reproducer
    ./002-ctimer-misses-non-threading-threads/run.sh      (about 3 minutes; output in run-output.txt)
Two cases, each next to a control threading.Thread burning the same pure-Python loop for 5 s at sample_rate=100:
- raw: a thread started with _thread.start_new_thread (load.py RAW=1, leaf burn_raw_leaf)
- native: a pthread created by C (ctypes libc.pthread_create) that calls into Python through a ctypes callback,
  i.e. the PyGILState_Ensure path used by C libraries that call back into Python (native_thread.py, leaf burn_native_leaf)
Expected CPU = time.thread_time() of each thread; profiled = sum of pprof values of the stacks with that leaf.

## Observed (run-output.txt; 3 versions x 2 cases, 1 run each + 2 earlier runs on 3.12, all identical for CTimer)
    CTimer  raw     profiled 0.000 s vs 2.50 s CPU (ratio 0.000) on 3.10, 3.12, 3.14
    CTimer  native  profiled 0.000 s vs 2.48-2.50 s CPU (ratio 0.000) on 3.10, 3.12, 3.14
    CTimer  control threading.Thread ratio 0.995-0.996
    PySpy   raw 0.90-1.00, native 0.94-1.05 ; ITimer raw/native ~0.55-0.69 (same as its control thread, see 001)
Full decoded CTimer profile (3.12 native case), the only stack in the upload:
    [2500000000] Thread._bootstrap;Thread._bootstrap_inner;Thread.run;py_thread;burn_py_leaf
PySpy for the same program additionally has
    [2480000000] native_entry@native_thread.py:21;burn_native_leaf@native_thread.py:10

## Root cause
CTimer arms a per-thread timer_create() timer only for OS thread ids passed to signal_sampler::thread_created
(signal-timer/src/lib.rs Timer::thread_created). Those come only from the Python wrappers installed by
python/pyroscope/__init__.py _install_stack_threads (Thread._set_native_id hook) and from the
threading._active snapshot at configure (signal_backend.rs threads::attach). Threads started with
_thread.start_new_thread and foreign threads that attach via PyGILState_Ensure never run Thread._set_native_id
(ctypes/C callers create a _DummyThread only if threading.current_thread() is called), so no timer is ever armed and
their CPU disappears from the profile. Nothing in the profile shows the loss.

## Variant: foreign threads that do call threading.current_thread() (run_dummy.sh, run_dummy-output.txt)
Calling threading.current_thread() in the foreign thread creates a _DummyThread, whose __init__ runs the hooked
_set_native_id, so a single such thread is sampled (0.995-0.998 on 3.10-3.14). But on 3.10, 3.11 and 3.12, when
that foreign thread exits and a second one starts (glibc hands it the same pthread_t, i.e. the same threading ident),
threading.current_thread() returns the stale _DummyThread left in threading._active (native_id of the dead thread),
so _set_native_id never runs again and the new OS thread never gets a timer:
    3.10: a 0.995, b 0.000 (b: ident same as a, real native id 16, _DummyThread.native_id 15)
    3.11: a 0.995, b 0.000
    3.12: a 0.998, b 0.000
    3.13: a 0.997, b 0.995 ; 3.14: a 0.995, b 0.996 (CPython 3.13 creates a fresh _DummyThread)
So on 3.10-3.12 only the first of a sequence of foreign threads (e.g. a C library that spawns a thread per callback)
is ever profiled with CTimer. Same root cause: registration exists only through threading's Python-level hooks, and
LIVE (signal_backend.rs threads) keeps the dead tid for that ident.
