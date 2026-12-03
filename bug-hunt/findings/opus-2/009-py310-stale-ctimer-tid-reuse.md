# 009 Python 3.10 + CTimer: threads already running at configure() are never unregistered; a later thread reusing the tid is never sampled

Severity: missing-profile (the new thread gets zero samples; nothing is counted as dropped). Also leaks one kernel POSIX
timer per such exited thread for the life of the session.
Affected: CPython 3.10 only (3.11+ is cleaned up by the Thread._delete hook; covered there by the
ctimer_preexisting_thread_cleanup lifecycle test, which is skipped on 3.10). Signal + CTimer (Linux default). Commit tested: 6efc471.
Reproduced 1/1 per configuration (4 configurations, controls behave as expected).

## Reproducer

    cd 009-py310-stale-ctimer-tid-reuse && ./run.sh      # python:3.10.22-slim (bug) and python:3.11.18-slim (control), release wheels

repro.py: start thread `old` (threading.Thread), then import pyroscope + configure(CTimer); let `old` exit; force the kernel to
hand out old's tid again (REUSE=1 writes old_tid-1 to /proc/sys/kernel/ns_last_pid, which is why the container runs with
--privileged; this only simulates pid wrap-around, which happens naturally in long-running processes with thread churn
after pid_max allocations); start `new` (threading.Thread) that burns 2 s thread CPU; decode the profile and sum the weight of
complete stacks containing new_worker.

## Observed

    python=3.10.22 REUSE=1 old_tid=11 new_tid=11 new_thread_cpu=2.00s sampled_new_worker=0.00s     <-- bug
    python=3.10.22 REUSE=0 old_tid=11 new_tid=18 new_thread_cpu=2.00s sampled_new_worker=1.99s     control (no reuse)
    python=3.11.18 REUSE=1 old_tid=11 new_tid=11 new_thread_cpu=2.00s sampled_new_worker=1.99s     control (3.11 _delete hook)
    python=3.11.18 REUSE=0 ...                                         sampled_new_worker=1.99s

Expected: ~2.0 s for new_worker in all four.

## Root cause

python/pyroscope/__init__.py:227-238: on 3.10 unregistration is done by wrapping Thread._bootstrap_inner; a thread that was
already inside the original _bootstrap_inner when the hook was installed never runs the wrapper, so unregister_thread is never
called for it (on 3.11+ the _delete hook is reached by pre-existing threads, see the comment at line 212). Its entry stays in
LIVE and its CTimer stays in Timer's map (rust/src/signal_backend.rs threads::register_thread/attach,
rust/crates/signal-timer/src/lib.rs:156-170). When the tid is reused, register_thread -> Timer::thread_created finds the
occupied entry and "does nothing if tid already has a timer", so the new thread keeps the dead thread's timer, whose clock is
the dead thread's CPU clock and never fires.

## Coordinator verification (opus-2, 2026-12-03T04:33Z)
Re-ran ./run.sh (python:3.10.22-slim and python:3.11.18-slim, manylinux wheels of 6efc471); reproduced 1/1 (run-output-verify.txt):
    python=3.10.22 REUSE=1 old_tid=10 new_tid=10 new_thread_cpu=2.00s sampled_new_worker=0.00s   <- bug
    python=3.10.22 REUSE=0 new_tid=18 sampled 1.99s ; python=3.11.18 REUSE=1 and REUSE=0 sampled 1.99s
Side observation (same run, not a separate finding): on 3.10 every threading.Thread stack under CTimer contains an extra
_bootstrap_inner frame, i.e. _bootstrap;_bootstrap_inner;_bootstrap_inner;run;new_worker, because the 3.10 hook in
python/pyroscope/__init__.py:232 wraps Thread._bootstrap_inner with a Python function of the same name, so the profiler's
own wrapper appears in user profiles (3.11+ stacks are Thread._bootstrap;Thread._bootstrap_inner;Thread.run;...).
