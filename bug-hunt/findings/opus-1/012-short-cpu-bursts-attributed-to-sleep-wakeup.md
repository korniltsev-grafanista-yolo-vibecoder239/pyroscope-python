<!-- opus-1 finding 012-short-cpu-bursts-attributed-to-sleep-wakeup, promoted from ~/signal-bug-hunt/work/opus-1/pprof/003-cpu-samples-skid-to-sleep-wakeup (found by subagent opus-1-pprof) -->

# 003: Signal profiler moves the CPU of short bursts onto the sleep/wakeup line (CTimer); ITimer loses almost all of it

Severity: wrong-profile (CTimer: total weight is roughly right, but most of it sits on the wrong frame/line), missing-profile (ITimer).
Affected: CPython 3.10, 3.12, 3.14 tested (the mechanism does not depend on the version), SignalTimer.CTimer at 100 and 1000 Hz, and ITimer.
PySpy on the same workload is correct. Tested commit: main 6efc471, wheels ~/signal-bug-hunt/artifacts/wheels-6efc471/.
Host: kernel 7.0.0-44-generic, CONFIG_HZ=1000, CONFIG_NO_HZ_FULL=y but no nohz_full= boot parameter, so plain tickless idle as on stock distro kernels.

Workload: an I/O-like pattern that is typical for request handlers. 4 threading.Threads each loop
`tN_work(50 us of pure-Python CPU)` (bursty.py line 13), then `time.sleep(5 ms)` (line 14), for 6 s.
Ground truth: workload-measured calls x 50 us = CPU inside tN_work, which is ~71-78% of the threads' CPU (time.thread_time). The rest is sleep/GIL overhead.

## Reproduce
    ~/signal-bug-hunt/findings/opus-1/012-short-cpu-bursts-attributed-to-sleep-wakeup/repro.sh            # 3.10 3.12 3.14
For each python:3.X-slim image with the 6efc471 wheel (capture server in the container), it runs Signal CTimer 100 Hz, CTimer 1000 Hz, ITimer 100 Hz
and PySpy 100 Hz. check.py prints the complete stacks with ms and %, and "expected share of tN_work >= X% ... observed Y%".
Kernel control without the SDK: `docker run --rm -v $PWD/itimer_control.py:/x.py:ro python:3.12.16-slim python3 /x.py`.

## Observed (repro-output.txt)
CPython 3.12, CTimer 1000 Hz (process CPU 0.322 s, work CPU 0.220 s):
       268ms  94.4%  <thread bootstrap> ; run            <- run(workload.py:14) = the time.sleep line
        16ms   5.6%  <thread bootstrap> ; run ; tN_work
    expected share of tN_work >= 71%; observed 6%
Share of the profile in tN_work, expected >= 70-78% in every row:
    CTimer 100 Hz:  3.10 41%, 3.12 30%, 3.14 19%
    CTimer 1000 Hz: 3.10 20%, 3.12 6%,  3.14 26%
    PySpy:          3.10 96%, 3.12 97%, 3.14 100%
Earlier runs on 3.12, same workload: NT=4 at 100 and 1000 Hz, 4 runs plus 1 more, all reproduced (63-92% on run(workload.py:14), 7-23% in tN_work). NT=2 at 100 Hz: 1/1 reproduced.
With one thread it depends on the rate: 100 Hz was correct in 2/2 runs (100% in tN_work, but only 5-6 samples); 1000 Hz showed 32-68% on the sleep line in 2/2 runs. With longer bursts it fades (4 threads, 2 ms bursts: 93% correct).
CTimer total weight stays close to the CPU (0.25-0.28 s of 0.30 s). It is the attribution that is wrong.
ITimer: the profile holds only 10-50 ms of the ~300 ms CPU, and part of that is [dropped: no_thread_state].
The no-SDK control shows the kernel delivering 1 of ~26 expected ITIMER_PROF signals for this pattern (ratio 0.04).
So the ITimer loss is the kernel's process CPU timer, not SDK code. With >= 2 threads, every Signal CTimer run reproduced it: 6 in repro-output.txt plus 6 earlier, 12/12.

## Expected
Samples land where the CPU is spent, as PySpy shows: >= ~70% of the weight on `... ; run ; tN_work`, and a small remainder on the sleep line.

## Root cause (hypothesis, consistent with the kernel control)
Linux checks POSIX CPU-timer and ITIMER_PROF expiry from the scheduler tick of the running task (run_posix_cpu_timers). The task-work
delivery then happens on return to user mode. A thread that runs 50 us bursts between sleeps is almost never on the CPU when a tick fires during its burst.
On a tickless-idle CPU the tick is restarted when the thread wakes up, so the expiry is detected in the wakeup or syscall-return path and SIGPROF
is delivered right after time.sleep()/GIL reacquire returns. The CTimer overrun count (rust/src/signal_sampler.rs:31-40 sample_count, si_overrun)
then adds all the accumulated periods to the stack at the wakeup site. The SDK code itself works as designed (rust/src/signal_sampler.rs:24,
rust/crates/signal-timer/src/ctimer.rs). The skid comes from the timer mechanism the Signal implementation relies on, so any I/O-bound
or GIL-contended service with short CPU bursts gets a flamegraph dominated by its sleep/recv/lock call sites.
The coordinator decides whether a kernel-mechanism limitation counts. PySpy (the default implementation) does not have it.

## Coordinator verification (opus-1)

Re-ran repro.sh 3.13 at ~04:09Z (a version the subagent had not tried): CTimer 100 Hz 4% in tN_work (96.4% on the run/sleep line), CTimer 1000 Hz 18%, ITimer 0% (50 ms total); PySpy 96% in tN_work; workload ground truth >= 67-74%. Reproduced 1/1 by coordinator (subagent 12/12 on 3.10/3.12/3.14). Caveat: the skid comes from how the kernel checks CPU-timer expiry (tick / wakeup path), not from SDK code; filed because CTimer is the default Signal timer and the resulting flamegraph is wrong for typical I/O-bound services. Note PySpy's absolute total is not CPU time (it over-reports), so compare shares, not totals.

Commit tested: main 6efc471 (wheels ~/signal-bug-hunt/artifacts/wheels-6efc471). Reproducer scripts: ~/signal-bug-hunt/findings/opus-1/012-short-cpu-bursts-attributed-to-sleep-wakeup/.

## Independent corroboration (opus-1-weights, 04:20Z)
A second subagent independently hit the same skew with an Event ping-pong / time.sleep(0) workload (100/300 us bursts: 86% of
thread CPU in the bursts, 6% of CTimer weight and 4% of ITimer weight there; per-thread totals correct, PySpy 86-100% in bursts),
and a plain C program using per-thread CPU timers shows the same placement (4-8% in-burst at 100/300 us, 13-65% at 1/3 ms,
70-96% at 5/15 ms). Scripts and notes: ~/signal-bug-hunt/findings/opus-1/012-short-cpu-bursts-attributed-to-sleep-wakeup/kernel-baseline-from-opus-1-weights/
(NOTE.md, pingpong.py, pp.c, run.sh). So the root cause is the kernel CPU-timer expiry mechanism, and a README caveat
(or a different sampling approach for bursty workloads) is the likely remedy.
