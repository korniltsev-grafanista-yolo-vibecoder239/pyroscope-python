<!-- codex-2 finding 008 (low), promoted from work/codex-2/exit/002 (subagent codex-2-exit) -->

# Python 3.10 CTimer: threads already running at the first CTimer configure() never unregister - their timers stay armed after they exit, and their tids stay in the registry forever

Severity: low (resource leak / stale state; no wrong samples observed). Affected: CPython 3.10 only, SignalTimer.CTimer
(3.12 and 3.14 controls are correct). Commit tested: main 6efc471, release wheels artifacts/wheels-6efc471.

## Reproduction (one command)

    ~/signal-bug-hunt/work/codex-2/exit/002-py310-ctimer-timers-armed-for-exited-preexisting-threads/run.sh 310   # controls: 312, 314

preexist_exit.py starts 50 threading.Thread workers that wait on an Event, then calls configure(Signal, CTimer), releases the
workers (they exit), counts POSIX timers in /proc/self/timers, shuts down, and starts a second CTimer session with
enable_logging=True.

## Observed vs expected

3.10.22:

    3.10.22 live threads 51 timers 51
    after the 50 pre-existing threads exited: live threads 1 timers 51     <- 50 timers still armed for exited threads
    after shutdown timers 0
    second session: live threads 1 timers 1
    + 50 x  WARN Pyroscope::Signal > failed to start the timer of thread <tid>: Invalid argument (os error 22)   (2nd session)

3.12.16 / 3.14.10 (expected behaviour):

    ... live threads 51 timers 51
    after the 50 pre-existing threads exited: live threads 1 timers 1
    after shutdown timers 0
    second session: live threads 1 timers 1        (no warnings)

Reproduced 4/4 runs on 3.10 (timer count and the 50 warnings), 0 on 3.12/3.14.

Impact: for the life of a session, one kernel POSIX timer per exited pre-existing thread stays allocated (never fires, the
thread's CPU clock is dead). The python-ident -> tid map (LIVE) keeps the dead entries for the life of the process, so every
later CTimer configure() tries timer_create for every dead tid and logs one warning each. Stale entries are cleaned only if
a later thread happens to reuse the same Python ident (register_thread replaces it). No wrong profile was observed.

## Root cause (code read, consistent with the observation)

python/pyroscope/__init__.py:228-238: on 3.10 the exit hook wraps Thread._bootstrap_inner and calls unregister after
orig_bootstrap_inner returns. Threads that were already running when the hooks were installed (first CTimer configure)
are already executing the original _bootstrap_inner, so they never reach the wrapper and unregister_thread
(rust/src/signal_backend.rs:207) is never called for them. _register_stack_threads (line 243) does register them, and
attach() (signal_backend.rs:269) arms a timer for every tid in LIVE, including dead ones in later sessions.
On 3.11+ the hook is Thread._delete, which already-running threads look up at exit, so it works there.

Found by codex-2-exit while checking CTimer thread churn / timers left armed (/proc/self/timers over time).
Heavy-churn runs (about 800-970 threads per run) on release 3.10/3.12/3.14 and ASAN 3.12/3.14 kept the timer count equal
to the live registered threads and 0 after shutdown; see ../STATUS.md.

## Coordinator verification (codex-2, 05:20Z)

Re-ran run.sh 310 and 312: 3.10 timers stay 51 after the 50 pre-existing threads exited and the second session logs 50 EINVAL warnings; 3.12 timers drop to 1, 0 warnings.
