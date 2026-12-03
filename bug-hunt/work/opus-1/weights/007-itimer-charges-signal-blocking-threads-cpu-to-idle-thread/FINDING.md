# ITimer charges the CPU of threads that block SIGPROF (e.g. native library threads) to an idle Python thread's stack

Severity: wrong-profile (CPU weight attributed to the wrong thread: an idle, sleeping/waiting Python stack)
Affected: SignalTimer.ITimer on CPython 3.10, 3.11, 3.12, 3.13, 3.14. CTimer does not misattribute (it just doesn't
sample such threads). PySpy is correct.
Commit tested: main 6efc471, wheels ~/signal-bug-hunt/artifacts/wheels-6efc471

## Reproduce

    ~/signal-bug-hunt/work/opus-1/weights/007-itimer-charges-signal-blocking-threads-cpu-to-idle-thread/repro.sh 3.12

native_masked.py (docker python:3.X-slim, capture server from ~/signal-bug-hunt/artifacts/harness-weights, sample_rate=100):
nativeburn.so (nativeburn.c, loaded with ctypes) starts a plain pthread with no Python thread state that burns 2.0 s of
CPU (CLOCK_THREAD_CPUTIME_ID). With BLOCK=1 the thread is created with all signals blocked, as C library worker threads
often are. Meanwhile the Python main thread only polls in idle_wait (time.sleep(0.01) loop, 0.002-0.007 s of CPU).
masked.py is the same with a Python threading.Thread that calls signal.pthread_sigmask(SIG_BLOCK, signal.valid_signals())
and burns 2 s of pure-Python CPU while main waits in Thread.join.

## Observed (decoded uploads, complete root-to-leaf stacks)

Native thread, ITimer, BLOCK=1 (3.12):

    idle_wait cpu=0.003 s -> profile 1.190 s
    native thread cpu=2.000 s
       1.190 <module>:native_masked.py;idle_wait:native_masked.py         (the only sample)

Same native thread, ITimer, BLOCK=0 (control): idle_wait 0.000 s; 1.260 [dropped: no_thread_state] (correct).
CTimer, BLOCK=1: no upload (nothing sampled, nothing attributed).
Other versions, ITimer BLOCK=1: idle_wait <module>;idle_wait gets 1.270 s (3.10.22), 1.430 s (3.11.18), 1.550 s (3.13.18),
1.300 s (3.14.10) for 0.004-0.007 s of real CPU.

Python thread blocking all signals, ITimer: main_wait (0.002 s CPU) gets 1.290 s on
<module>;main_wait;Thread.join;Thread._wait_for_tstate_lock (3.12), 1.180 s on <module>;main_wait;join;_wait_for_tstate_lock
(3.10), 1.230 s on <module>;main_wait;Thread.join (3.14); masked_worker 0.000 s.
PySpy on the same workload: 2.260 Thread._bootstrap;Thread._bootstrap_inner;Thread.run;masked_worker, main_wait 0.000.

(ITimer totals are ~60-65% of CPU on this VMware host for any workload, see 003. The point here is where the weight lands.)

Expected: a thread that uses ~0 CPU gets ~0 CPU weight. The blocked thread's CPU is either missing or reported as
[dropped: ...], as it is for the unblocked native thread. Actually 100% of the ITimer samples land on the idle thread's
wait stack, so the profile says the app spends its CPU sleeping in idle_wait / Thread.join.
Reproduced 8/8 native runs (3.10-3.14; 3.12 and 3.13 twice) and 4/4 masked-Python-thread runs (3.10, 3.12, 3.13, 3.14).

## Root cause

setitimer(ITIMER_PROF) (rust/crates/signal-timer/src/itimer.rs:9-16) generates a process-directed SIGPROF. When the thread
whose CPU time triggered it blocks SIGPROF, the kernel (complete_signal) delivers it to any other thread that does not
block it, including a thread sleeping in time.sleep or a lock wait, and wakes that thread up. The handler
(rust/src/signal_sampler.rs:24-29 -> unwind::handler, rust/crates/python-unwind/src/lib.rs:103-111) unwinds whatever
thread it runs on and charges it count * period, with no check that this thread was the one consuming CPU. The same path
also explains small amounts of CPU weight on sleeping threads during normal ITimer runs (a tick while the busy thread is
inside its own SIGPROF handler, where SIGPROF is blocked; measured <= 2 ms per thread over 4 s at 1000 Hz).
Fix direction (hypothesis, untested): count ITimer deliveries on a thread that has not used CPU since its previous sample
as dropped instead of sampling its stack, or document that ITimer misattributes CPU of signal-blocking threads.

## Checked: the SDK's own threads are not affected (04:20Z, coordinator angle)

sdkcpu.py (copied here; run: SCRIPT=sdkcpu.py ./run.sh 3.12 OUT TIMER=ITimer, then python3.15 analyze_sdk.py OUT): ITimer at 1000 Hz with upload_interval=1, a worker producing 4245 distinct stacks
over 3000 exec'd functions with 200-char names and long file paths (8 uploads), main idling in a time.sleep loop.
The SDK threads used 0.220 s of CPU (schedstat: python/14 0.135, python/15 0.057, python/16 0.017, reqwest-internal 0.011).
The idle main stack got 0.014 s, less than its own 0.025 s of CPU, and [dropped: no_thread_state] got 0.061 s. No SDK
thread blocks signals (no sigmask calls in rust/ or kindasafe/), so ticks taken on SDK threads are handled there and
counted as no_thread_state instead of being charged to app stacks. CTimer: idle_main 0.022 s for 0.024 s CPU.
