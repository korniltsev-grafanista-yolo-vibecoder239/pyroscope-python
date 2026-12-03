# 009 A thread that blocks signals (pthread_sigmask) has its CPU charged to another, idle thread's stack (ITimer) or dropped silently (CTimer)

Severity: wrong-profile (ITimer: CPU attributed to an off-CPU stack) / missing-profile (CTimer, silent).
Affected: Signal profiler, both timers, Python 3.10, 3.12, 3.14. PySpy correct. Commit tested: main 6efc471, wheels
artifacts/pyroscope_io-1.4.0-cp3XX-*-manylinux2014_x86_64.whl, images python:3.10.22/3.12.16/3.14.10-slim.
Not documented: AGENTS.md/README only constrain SIGSEGV/SIGBUS. Blocking all signals in worker threads so that
only the main thread handles them is a common Python and C pattern (signal.pthread_sigmask(SIG_BLOCK, signal.valid_signals())).

## Reproducer
    ./009-sigprof-masked-thread-cpu-misattributed/run.sh     (about 1.5 min; output in run-output.txt)
sigmask.py: worker "masked" blocks all signals and burns about 2.2 s of CPU in masked_leaf; worker "free" burns the same
in free_leaf; the main thread waits in Thread.join, which is off the CPU. 100 Hz, 5 s. Every decoded stack is printed.

## Observed (run-output.txt; a second run on each version gave the same shape)
py3.12 ITimer (masked 2.22 s, free 2.24 s of thread CPU):
    [1.39 s] <module>@sigmask.py:30;Thread.join@threading.py:1149;Thread._wait_for_tstate_lock@threading.py:1169
    [1.38 s] Thread._bootstrap;Thread._bootstrap_inner;Thread.run;free@sigmask.py:21;free_leaf@sigmask.py:13
    no masked_leaf stack at all
py3.12 CTimer: only the free_leaf stack (2.39 s); masked thread's 2.35 s absent, no drop marker.
py3.12 PySpy: masked_leaf 2.53 s and free_leaf 2.47 s, nothing on Thread.join.
3.10 ITimer: 1.60 s on <module>;join;_wait_for_tstate_lock ; 3.14 ITimer: 1.54 s on <module>;Thread.join.
So with ITimer, a thread that was blocked in join for the whole run shows up as the hottest stack.

## Root cause
ITimer: ITIMER_PROF sends a process-directed SIGPROF. The kernel (complete_signal) delivers it to a thread that does
not block it. When the CPU-burning thread blocks SIGPROF, it goes to another thread, here the main thread sleeping
in join. The handler (signal_sampler.rs signal_handler -> python-unwind handler) unwinds whatever thread it runs on
(PyGILState_GetThisThreadState), so the CPU period is charged to the wrong thread's stack.
CTimer: the SIGEV_THREAD_ID signal of the masked thread stays pending forever; the timer only adds overruns, so the
thread is never sampled. Neither case is counted. A possible check: compare si_value/si_timerid (CTimer) or the
current thread's CPU clock with the expected target, or document that worker threads must not block SIGPROF.
