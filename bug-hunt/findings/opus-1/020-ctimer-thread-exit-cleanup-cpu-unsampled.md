<!-- opus-1 finding 020-ctimer-thread-exit-cleanup-cpu-unsampled, promoted from ~/signal-bug-hunt/work/opus-1/registry/002-thread-exit-cleanup-cpu-unsampled (found by subagent opus-1-registry) -->

# 002 CTimer stops sampling a threading.Thread before it stops running Python: CPU of thread-exit cleanup (threading.local finalizers) vanishes

Severity: missing-profile (low-medium; real apps keep per-thread clients/connections/buffers in threading.local, whose
__del__ / weakref callbacks / context-manager-less close() run at thread exit; that CPU is silently missing, no drop marker).
Python: 3.10, 3.12, 3.14 reproduced (9/9 CTimer runs, 3 per version). Timer: CTimer only; ITimer and PySpy see it.
Commit tested: main 6efc471, wheels ~/signal-bug-hunt/artifacts/wheels-6efc471/ (manylinux x86_64).

## Reproduce

    ~/signal-bug-hunt/findings/opus-1/020-ctimer-thread-exit-cleanup-cpu-unsampled/repro.sh 3.12 3   # also 3.10, 3.14

repro.sh runs tlsdel.py in docker python:3.X-slim (--network none) with the wheel and the capture server from
~/signal-bug-hunt/artifacts/harness-weights; analyze.py decodes all uploads and compares, per uniquely named worker function,
profile weight with time.thread_time() CPU measured inside the thread. Runs CTimer Signal RUNS times, then ITimer Signal and
PySpy once.

Workload (sample_rate=100): one threading.Thread stores an object in a threading.local(), burns 1 s in w_run and returns.
When CPython clears the exiting thread's state, the object's __del__ burns 1 s in w_tls_del on that same OS thread
(thread_time inside __del__ is ~1.0 s, so it is this thread's CPU, not the main thread's).

## Observed (3.12 CTimer; 3.10/3.14 identical shape)

    worker              cpu_s  profile_s   ratio
    w_run               0.998      0.990   0.992
    w_tls_del           0.999      0.000   0.000
       0.990 Thread._bootstrap;Thread._bootstrap_inner;Thread.run;body;w_run;burn      (only stack in the profile)

## Expected (PySpy on 3.12, same workload; ITimer shows the same two stacks with the host's known ITimer undercount)

       1.220 Thread._bootstrap;Thread._bootstrap_inner;Thread.run;body;w_run;burn
       1.150 Conn.__del__;w_tls_del;burn
    ITimer 3.12: 0.870 Conn.__del__;w_tls_del;burn / 0.690 ...;w_run;burn
i.e. CTimer should report ~1 s for Conn.__del__:tlsdel.py;w_tls_del:tlsdel.py;burn:tlsdel.py (about half the weight).
(3.10 frame names are __del__ / _bootstrap / _bootstrap_inner without class qualnames; 3.10 CTimer also shows the SDK
_bootstrap_inner:__init__.py wrapper frame = opus-1/004.)

## Root cause

The thread's CTimer is deleted from inside Thread._bootstrap_inner, while the thread still has Python work to do:
- 3.11+: the Thread._delete wrapper calls unregister(self.ident) (python/pyroscope/__init__.py:216-221), and
  _bootstrap_inner calls _delete in its finally block;
- 3.10: the _bootstrap_inner wrapper calls unregister right after the original returns (python/pyroscope/__init__.py:232-235).
unregister_thread (rust/src/signal_backend.rs:207-214) -> Timer::thread_removed (rust/crates/signal-timer/src/lib.rs:174)
deletes the per-thread CPU timer. After that, CPython still runs Python code on the thread in PyThreadState_Clear
(threading.local dicts, thread-state-owned objects, their __del__/weakref callbacks, gc triggered there). That code is
never sampled. Unregistering only when the OS thread actually ends (e.g. a thread-exit hook in native code, or deleting
the timer lazily when the tid dies) would close the gap; deleting the timer early is otherwise only needed for tid reuse.

## Coordinator verification (opus-1)

Re-ran repro.sh 3.14 1 at ~05:00Z: CTimer w_tls_del (threading.local __del__ at thread exit) 0.999 s CPU -> 0.000 s weight, w_run 0.995 -> 0.990; ITimer shows Conn.__del__;w_tls_del;burn 0.660 s; PySpy 1.110 s. Reproduced 1/1 by coordinator (subagent 9/9 on 3.10/3.12/3.14).

Commit tested: main 6efc471 (wheels ~/signal-bug-hunt/artifacts/wheels-6efc471). Reproducer scripts: ~/signal-bug-hunt/findings/opus-1/020-ctimer-thread-exit-cleanup-cpu-unsampled/.
