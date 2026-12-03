<!-- opus-1 finding 002-ctimer-sub-period-thread-cpu-lost, promoted from ~/signal-bug-hunt/work/opus-1/weights/002-ctimer-short-thread-cpu-truncated (found by subagent opus-1-weights) -->

# CTimer drops each thread's last partial sampling period: threads using less CPU than one period are never sampled

Severity: wrong-profile / missing-profile (systematic weight bias, silently lost CPU, no [dropped] frame)
Affected: CPython 3.10, 3.11, 3.12, 3.13, 3.14; SignalTimer.CTimer (default on Linux), any sample_rate (tried 100, 250, 1000).
Not affected: ITimer (process-wide clock), PySpy.
Commit tested: main 6efc471, wheels ~/signal-bug-hunt/artifacts/wheels-6efc471

## Reproduce

    ~/signal-bug-hunt/findings/opus-1/002-ctimer-sub-period-thread-cpu-lost/repro.sh 3.12   # or 3.10 .. 3.14

churn.py (docker python:3.X-slim, wheel installed, capture server from ~/signal-bug-hunt/artifacts/harness-weights)
configures Signal+CTimer at sample_rate=100 (period 10 ms) and runs, concurrently:
- w_long: one long-lived threading.Thread burning 2.0 s of pure-Python CPU (1 ms burn / 0.5 ms sleep);
- w_short: COUNT short-lived threading.Threads, started one after another, each burning CPU_MS ms of pure-Python CPU
  (2.0 s in total). Thread CPU is measured with time.thread_time() inside each thread.

## Observed (decoded uploads, complete root-to-leaf stacks), 3.13, CPU_MS=5, COUNT=400

    worker              cpu_s  profile_s   ratio
    w_long              2.001      1.990   0.995
    w_short             2.002      0.000   0.000
       1.780 Thread._bootstrap;Thread._bootstrap_inner;Thread.run;w_long;w_long_body;spin
       0.210 Thread._bootstrap;Thread._bootstrap_inner;Thread.run;w_long;w_long_body
       0.040 <module>;Thread.start
    (no stack containing w_short, and no [dropped: ...] sample)

Same workload with PySpy (3.12):

    w_long 2.000 -> 1.860 | w_short 2.001 -> 2.110
       2.110 Thread._bootstrap;Thread._bootstrap_inner;Thread.run;w_short;spin
       1.790 Thread._bootstrap;Thread._bootstrap_inner;Thread.run;w_long;w_long_body;spin

CTimer ratio of w_short weight to its CPU vs per-thread CPU (3.12, 100 Hz): 3 ms -> 0.000, 5 ms -> 0.000, 8 ms -> 0.000,
15 ms -> 0.667, 25 ms -> 0.800, i.e. exactly floor(cpu / 10 ms) * 10 ms / cpu. At 250 Hz with 3 ms threads -> 0.000;
at 1000 Hz with 0.7 ms threads -> 0.000. The long-lived control thread is always 0.977-0.999.

Expected: the w_short stack carries ~50% of the total weight (its share of CPU) within sampling noise, like PySpy shows.
Actually it carries 0%, and half of the process CPU disappears without a trace.

Reproduced: CPU_MS=5 COUNT=400 at 100 Hz gives w_short 0.000-0.005 on 3.10.22, 3.11.18, 3.12.16, 3.13.18 and 3.14.10
(5/5 versions, plus 7 more runs on 3.12 with other CPU_MS and rates, all matching floor(cpu/period)).

Real-world impact: thread-per-request servers, short helper threads (e.g. threads that do one DNS lookup, one
compression or one request) and any thread that does less than one period (10 ms at the default rate) of CPU are
invisible; longer-lived threads lose on average half a period each, so the bias grows with thread churn.

## Root cause

rust/crates/signal-timer/src/ctimer.rs:20-41 creates a timer on the new thread's own CPU clock
(MAKE_THREAD_CPUCLOCK(tid, CPUCLOCK_SCHED)) with it_value = it_interval = interval, relative to the thread's CPU time when
register_thread runs (from the threading.Thread._set_native_id hook, python/pyroscope/__init__.py:206-209). The first
signal comes only after the thread has used one full period of CPU, and the CPU since the last expiry is discarded when
the thread exits (thread_removed deletes the timer, rust/crates/signal-timer/src/lib.rs:174-184). Every thread therefore
loses cpu mod period, and a thread with less than one period of CPU gets no sample at all. ITimer does not have this bias
because there is one process-wide clock. (Hypothesis for a fix, not tested: start each thread's timer with a random
it_value in (0, interval] so the expected sample count equals cpu/period.)

## Coordinator verification (opus-1)

Re-ran repro.sh 3.12 at 03:52Z: CTimer w_short ratio 0.000 (5 ms threads), 0.667 (15 ms), 0.800 (25 ms), matching floor(cpu/period); w_long 0.987-1.000; PySpy w_short 0.985. Reproduced 1/1 by coordinator (subagent 5/5 versions).

Commit tested: main 6efc471 (wheels ~/signal-bug-hunt/artifacts/wheels-6efc471). Reproducer scripts: ~/signal-bug-hunt/findings/opus-1/002-ctimer-sub-period-thread-cpu-lost/.

## Note from opus-1-reconfig (04:39Z)
The loss compounds across sessions: each shutdown()+configure() recreates every thread's CPU timer from zero, so a thread
loses up to one period per session. In a 16-session run at 37 Hz, threads with less than one period of CPU per session got
nothing and the weight/CPU ratio fell to 0.37-0.63 (subagent run, not re-run by the coordinator).
