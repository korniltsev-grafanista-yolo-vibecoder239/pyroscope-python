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

## Coordinator verification (opus-2, 2026-12-03T03:55Z)
Re-ran run.sh with PYVERS=3.11 (python:3.11.18-slim, shared manylinux cp311 wheel of 6efc471); output in
002-ctimer-misses-non-threading-threads/run-output-verify-3.11.txt. Reproduced 1/1:
    CTimer raw (_thread.start_new_thread) profiled 0.000 s vs 2.491 s CPU; control threading.Thread 0.991
    CTimer native (C pthread + ctypes callback) profiled 0.000 s vs 2.501 s CPU; control 0.998
    ITimer raw/native 0.607/0.599 (same as its control, see 001); PySpy raw/native 1.005/1.030
Note: overlaps the codex-2 focus (threads started via _thread and C); reproduced independently here.

## Variant: foreign threads that DO call threading.current_thread() (sub-hunter run_dummy.sh, run_dummy-output.txt)
threading.current_thread() in a foreign thread creates a _DummyThread whose __init__ runs the hooked _set_native_id, so a
single such thread is sampled. But on 3.10-3.12, when that foreign thread exits and a second one starts (glibc reuses the
pthread_t, so the same threading ident), current_thread() returns the stale _DummyThread left in threading._active with the
dead thread's native_id, _set_native_id never runs again, and the new OS thread never gets a timer. 3.13+ create a fresh
_DummyThread and are fine. Sub-hunter: 3.10 b 0.000, 3.11 b 0.000, 3.12 b 0.000, 3.13 b 0.995, 3.14 b 0.996.
Coordinator verification (04:48Z), PYVERS="3.11 3.13" ./run_dummy.sh (note: the script's idents column reads ./runs, so the
idents below are taken from the coordinator's own run dirs runs-verify-dummy/nr-3.1x/stdout.txt); reproduced 1/1:
    3.11: single foreign thread 0.998; sequential a 0.996, b profiled 0.000 s of 1.915 s CPU;
          idents a=(same ident, native 15, _DummyThread.native_id 15), b=(same ident, real native 16, _DummyThread.native_id 15)
    3.13: single 0.996; a 0.998, b 0.996 (fresh _DummyThread, native_id 16) - control
