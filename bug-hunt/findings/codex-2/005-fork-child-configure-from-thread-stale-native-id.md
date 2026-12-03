<!-- codex-2 finding 005, promoted from work/codex-2/fork/002 (subagent codex-2-fork) -->

# 002 CTimer on 3.10-3.12: configure() from a non-main thread in a fork child registers the main thread under the parent's stale native_id; the main thread is never sampled

Severity: missing-profile (in the child, 100% of the main thread's CPU is missing; only a WARN log line appears, and only with enable_logging).
Python: 3.10, 3.11, 3.12 (reproduced). 3.13 and 3.14 not affected: CPython refreshes Thread.native_id after fork there.
Timer: CTimer only. ITimer samples the main thread; PySpy samples the main thread.
Commit tested: main 6efc471 (prebuilt manylinux wheels ~/signal-bug-hunt/artifacts/wheels-6efc471).

## Scenario

This is the supported fork usage: either the parent never ran pyroscope, or it called shutdown() before
the fork (PARENT_RUN=1). The fork child calls pyroscope.configure(cpu_implementation=Signal,
signal_timer=CTimer) from a helper thread instead of the thread that forked. Examples: lazy or background
initialisation, a framework hook that runs on a worker thread, or configure() inside a thread pool task.
The child's main thread then burns 1.0 s of CPU (thread_time based) and a helper thread burns 0.3 s.

## Reproduce

    ~/signal-bug-hunt/work/codex-2/fork/002-fork-child-configure-from-thread-main-stale-native-id/repro.sh                 # 3.10-3.14, configure from thread and from main
    ~/signal-bug-hunt/work/codex-2/fork/002-fork-child-configure-from-thread-main-stale-native-id/repro.sh 3.12 thread
    PARENT_RUN=1 .../repro.sh 3.12 thread                       # parent profiled + shutdown() before fork: same failure
    .../repro.sh 3.12 thread pyspy                               # control: PASS

The workload is cfg_thread.py, run through ~/signal-bug-hunt/artifacts/harness/run.sh (docker
python:3.X-slim, capture server, --network none). check.py decodes the child upload and asserts the complete
stacks and weights.

## Observed (3.12, configure from a thread; 3.10 and 3.11 are identical)

    child pid=14 get_native_id(main)=14 main_thread().native_id=13
    WARN  Pyroscope::Signal > failed to start the timer of thread 13: Invalid argument (os error 22)
      child total 0.29s
         0.29s 100.0%  Thread._bootstrap ; Thread._bootstrap_inner ; Thread.run ; child_helper ; burn_cpu
    FAIL                                  <- '<module> ; child_main ; burn_cpu' (1.0 s of CPU) is missing

## Expected (same script with configure() on the main thread, or on 3.13/3.14, or with PySpy)

      child total 1.29s
         0.99s  77%  <module> ; child_main ; burn_cpu
         0.29s  23%  Thread._bootstrap ; Thread._bootstrap_inner ; Thread.run ; child_helper ; burn_cpu

## Counts

FAIL in 3/3 runs on 3.10 and 4/4 on 3.12 (repeat.txt, run-all.txt), 1/1 on 3.11, and 1/1 on 3.12 with
PARENT_RUN=1 (run-parent-shutdown-first.txt). PASS in 1/1 runs of each of these: 3.13 and 3.14 configure
from a thread, 3.10-3.14 configure from main, and 3.12 with PySpy (run-pyspy.txt).
run-itimer.txt (3.12 ITimer) shows the main thread sampled at 86%. It prints FAIL only because the
known ITimer undercount (F5) puts the total at 0.78 s, below check.py's 1.1 s floor. Not this bug.

## Root cause (verified: the printed native_id and the EINVAL warning match the code)

python/pyroscope/__init__.py:242-250 `_register_stack_threads`, called from rust/src/signal_backend.rs:215-245
threads::install() on configure:

    native_id = (threading.get_native_id() if tid == current_id
                 else getattr(thread, "native_id", None) or tid)

The comment there already says "Older Python versions retain the parent's Thread.native_id after fork".
Only the thread that calls configure() gets the fresh id. On 3.10-3.12, every other thread in
threading._active after fork still reports the parent's tid. That includes the main thread, or whichever
thread forked. The surviving thread's Thread.native_id is stale on these versions (CPython does not call
_set_native_id in threading._after_fork before 3.13). attach() (signal_backend.rs:260-266) calls
thread_created with that tid, and timer_create(SIGEV_THREAD_ID, parent tid) fails with EINVAL, which is only
logged as a warning. The thread never gets a CPU timer. Hypothesis for a fix direction: in a fork child, the
thread that forked is the only surviving OS thread. Register it with a native id obtained in an
os.register_at_fork(after_in_child) hook rather than from Thread.native_id.

## Coordinator verification (codex-2, 04:42Z)

Re-ran: 3.12 Signal CTimer configure-from-thread FAIL 1/1 (EINVAL warning for stale tid 13, child main thread 1.0 s
missing, only child_helper 0.29 s); 3.12 PySpy PASS (77/23 split); 3.13 Signal CTimer PASS (77/23).
