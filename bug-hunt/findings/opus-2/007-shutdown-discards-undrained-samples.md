# 007 shutdown() silently discards every sample still in the signal ring buffer: the last <=10 ms of every session, and under GIL-free load a backlog of up to ~18 s of CPU

Severity: missing-profile (silent: neither stacks nor [dropped: ...] markers), plus wrong-profile time skew (backlog is
reported in the window in which it is drained, not sampled).
Affected: Signal profiler, CTimer and ITimer, version independent Rust code; reproduced on 3.11, 3.12, 3.14.
Commit tested: main 6efc471. Wheels: /home/user/signal-bug-hunt/artifacts/ manylinux cp311/cp312/cp314 (release builds).
Found independently by two opus-2 sub-hunters (load/005 and asan/003); merged here. Their full reports: load-backlog-repro/REPORT.md
and tail-repro/REPORT.md in 007-shutdown-discards-undrained-samples/.

## Reproducers
1. Tail loss (any workload, every shutdown/restart/atexit):
       007-shutdown-discards-undrained-samples/tail-repro/run.sh       # IMAGE=python:3.1x-slim TIMERS="CTimer ITimer"
   100 x { configure(Signal, sample_rate=1000); burn 20 ms of thread CPU; [sleep SLEEP]; shutdown() }, docker --cpus=2.
   Expected = measured thread CPU (2.00 s); reported = sum of all decoded pprof values incl. [dropped: *].
2. Backlog loss (GIL-free CPU in many threads, producers outrun the bounded drain; needs ~8+ idle cores):
       007-shutdown-discards-undrained-samples/load-backlog-repro/run.sh   # PYVER=3.12|3.14
   16 threading.Thread workers in hashlib.sha256(8 MiB) for 10 s, sample_rate=2000, upload_interval=5, CTimer;
   TAIL=0: shutdown() right after the workers finish; TAIL=3: idle 3 s first. ACCOUNTING compares sum of worker
   time.thread_time with profiled worker stacks + drop markers.

## Observed
Tail (CTimer, rate 1000, 20 ms per session):
    sub-hunter 3.14: SLEEP=0 ratio 0.47 (0.60, 0.69 earlier), SLEEP=0.05 ratio 0.93; ITimer 0.42 vs 0.54. 4/4 runs.
    coordinator 3.11 (python:3.11.18-slim): SLEEP=0 expected 2.00 s reported 0.91 s (0.46), SLEEP=0.05 1.86 s (0.93),
    no drop markers in either. 1/1.
Backlog (silent = measured - profiled - drop markers):
    sub-hunter 3.12: TAIL=0 silent loss 0.03 s, 18.35 s (15.6%), 18.73 s (14.0%); TAIL=3 0.01 s each; the idle 3 s third
    window holds 18.2-19.0 s of CPU (time skew). 2/3 + 3 ad-hoc pairs.
    coordinator 3.14 (python:3.14.10-slim): TAIL=0 silent 17.63 s (15.4%), 18.71 s (14.5%), 2.83 s (3.3%);
    TAIL=3 0.010 / 0.012 / 0.013 s. 3/3 (load-backlog-repro/run-output-verify-3.14.txt).
    The backlog part depends on host idle cores (asan sub-hunter's 12-thread variant: 0.86 on an idle-ish host, 0.98-0.99 when loaded).

## Root cause (code reading, consistent with both reproducers)
- rust/src/signal_backend.rs:44-60: the sampler thread loops { sleep(10 ms); lock; session.drain() } and
  rust/src/signal_sampler.rs:60,147-166 drain() pops at most MAX_DRAIN_STACKS = 64 records per wakeup (~6400 records/s
  ceiling, see the TODO at signal_backend.rs:52); past that the ring fills and pushes fail as [dropped: buffer_dropped].
- shutdown: rust/src/pyroscope.rs PyroscopeAgent shutdown/stop builds the final snapshot and stops the sampler thread
  (signal_backend.rs:80-88 shutdown_thread: running=false, join) without a final drain to Empty; records still in the ring
  are then discarded by the next SignalHandlerSession::start ("Discard what a previous session left behind",
  signal_sampler.rs:111-115) and are never added to METRICS drop counts, so no marker appears.
Fix idea (hypothesis): after stopping the timer, drain until Empty before the final report, and count discarded records.
