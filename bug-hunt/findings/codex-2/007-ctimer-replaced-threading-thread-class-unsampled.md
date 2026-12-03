<!-- codex-2 finding 007, promoted from work/codex-2/fork/004 (subagent codex-2-fork) -->

# 004 CTimer: if threading.Thread was replaced by a subclass before configure(), the hooks go only on that subclass; threading.Timer and every thread built from the real Thread class are never sampled

Severity: missing-profile (100% of the CPU of the affected threads is missing; no warning).
Python: 3.10, 3.11, 3.12, 3.13, 3.14 (all reproduced). Timer: CTimer only. ITimer and PySpy are correct.
Commit tested: main 6efc471 (prebuilt manylinux wheels ~/signal-bug-hunt/artifacts/wheels-6efc471).

This differs from the known "CTimer misses threads not created by threading.Thread" (F2). Here every
thread is a real threading.Thread instance (threading.Timer, or a direct instance of the original class).
They are missed only because the class hooks were installed on the wrong class.

## Scenario (hooks.py, SCEN=replace_class)

Before pyroscope.configure(), a library replaces threading.Thread with its own subclass. This is a
monkeypatching or instrumentation pattern:

    Orig = threading.Thread
    class LibThread(Orig): pass
    threading.Thread = LibThread

Then three threads each burn 0.4 s of thread CPU (time.thread_time):
- threading.Timer(0.01, w_timer). Timer subclasses the original Thread class.
- threading.Thread(target=w_lib), which is now a LibThread.
- Orig(target=w_plain): code that kept a reference to the original class, like any
  `from threading import Thread` or a Thread subclass defined at import time.

## Reproduce

    ~/signal-bug-hunt/work/codex-2/fork/004-ctimer-replaced-threading-thread-class-unsampled/repro.sh                    # 3.10-3.14 Signal CTimer
    .../repro.sh "3.10 3.14" pyspy                      # control
    .../repro.sh "3.10 3.12 3.14" signal itimer         # control

This uses ~/signal-bug-hunt/artifacts/harness/run.sh (docker python:3.X-slim, capture server, --network none).
check.py asserts complete stacks: <bootstrap frames> ; <run> ; w_X ; burn, each about 1/3 of the total.

## Observed (CTimer, identical on 3.10-3.14, run-ctimer.txt)

      total 0.39s
        0.39s 100.0%  Thread._bootstrap ; Thread._bootstrap_inner ; Thread.run ; w_lib ; burn
      shares {'w_timer': 0.0, 'w_lib': 1.0, 'w_plain': 0.0}
    FAIL

## Expected (PySpy 3.10/3.14 run-pyspy.txt, ITimer 3.10/3.12/3.14 run-itimer.txt; 3.12 PySpy shown)

      total 1.24s
        0.43s 34.7%  Thread._bootstrap ; Thread._bootstrap_inner ; Thread.run ; w_plain ; burn
        0.42s 33.9%  Thread._bootstrap ; Thread._bootstrap_inner ; Timer.run ; w_timer ; burn
        0.39s 31.5%  Thread._bootstrap ; Thread._bootstrap_inner ; Thread.run ; w_lib ; burn

Counts: CTimer FAIL 5/5 (one run per version, 3.10-3.14) plus 2/2 more on 3.12 (an exploratory run and a rerun). PySpy PASS 2/2 (plus the 3.12
exploratory run), ITimer PASS 3/3.

The order matters. The same replacement done after configure() passes on 3.12 CTimer: run with
SCEN=replace_after (run-replace-after-configure-3.12.txt) gives shares 0.331 / 0.331 / 0.331, because the
subclass inherits the already-patched methods.

## Root cause (verified by reading the code; consistent with the per-class result)

python/pyroscope/__init__.py:203 `_install_stack_threads` does `Thread = threading.Thread`. It then
assigns the wrapped `_set_native_id` (and `_delete` on 3.11+, `_bootstrap_inner` on 3.10) as attributes of
that object. When threading.Thread has been replaced by a subclass, only the subclass gets the hooks.
The original class, and every subclass of it created earlier (threading.Timer, library Thread subclasses),
keeps the unwrapped methods. Those threads never call register_thread, never get a CPU timer, and are
never sampled. Hypothesis for a fix: patch the class that actually defines the methods, for example
threading.Thread.__mro__ entries whose __dict__ holds _set_native_id, or the module-level original
class. Not verified which real-world libraries replace threading.Thread (no network to check, e.g.
eventlet/gevent-style monkeypatching).

## Other hook scenarios checked on 3.12 (CTimer vs PySpy, no bug; ~/.cache/codex-2-fork/h-*)

threading.settrace and threading.setprofile set before configure: the trace function's own `tr` frame
shows up in about 9% of the samples. That is real tracer CPU. Other checks:
- A thread started before pyroscope is imported.
- run() raising, followed by another thread.
- ThreadPoolExecutor workers reused across shutdown()/configure().
- A thread started from an atexit handler.
- Thread.start and Thread.run wrapped after configure.
All of these give stacks and weights that match PySpy.

## Coordinator verification (codex-2, 05:20Z)

Re-ran repro.sh 3.12: Signal CTimer FAIL 1/1 (only w_lib sampled, 0.39 s; w_timer and w_plain 0); PySpy PASS 1/1 (0.336/0.351/0.313 shares).
