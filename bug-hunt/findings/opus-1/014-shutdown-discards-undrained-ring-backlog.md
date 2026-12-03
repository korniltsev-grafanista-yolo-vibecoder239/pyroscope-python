<!-- opus-1 finding 014-shutdown-discards-undrained-ring-backlog, promoted from ~/signal-bug-hunt/work/opus-1/weights/006-shutdown-discards-undrained-ring-backlog (found by subagent opus-1-weights) -->

# shutdown() silently discards every stack still waiting in the ring buffer: up to seconds of CPU burned before shutdown() never appear in any upload

Severity: missing-profile (silent weight loss, no [dropped: ...] frame), load-dependent
Affected: Signal profiler, CTimer and ITimer, CPython 3.10-3.14 (tested 3.12 in depth, also 3.10 and 3.14).
The loss is large once the process produces more stacks than the sampler thread drains (MAX_DRAIN_STACKS=64 per
10 ms, i.e. at most 6400 stacks/s). At sample_rate=1000 that is about 12+ busy cores; at the default 100 Hz it would need
64+ busy cores, or a starved sampler thread. Without a backlog the tail loss is at most the last ~10 ms (one sample per
thread, within noise: 1 thread, 200 ms burn right before shutdown -> 0.95-0.99 of its CPU).
Commit tested: main 6efc471, wheels ~/signal-bug-hunt/artifacts/wheels-6efc471

## Deterministic, load-independent variant (added 04:10Z after the coordinator's loaded-host re-run)

    ~/signal-bug-hunt/findings/opus-1/014-shutdown-discards-undrained-ring-backlog/repro_deterministic.sh 3.12 3

tail3.py (CTimer, sample_rate=100, 8 threads): each worker blocks SIGPROF with signal.pthread_sigmask, burns 0.5 s of
pure-Python CPU (time.thread_time()), then waits. Main releases them all; each calls deliver(), which unblocks SIGPROF, so
its pending CTimer signal is handled at once (count = 1 + si_overrun, ~50 periods judging by the control weight) and the handler pushes one ring record per thread
carrying ~0.5 s of weight (stack Thread._bootstrap;Thread._bootstrap_inner;Thread.run;worker;deliver;pthread_sigmask).
When all 8 have delivered, main calls pyroscope.shutdown() immediately (GAP=0) or after 0.1 s (GAP=0.1, control).
SIGPROF masking is only a way to put a known weight into the ring at a known moment. It is not a SIGSEGV/SIGBUS
precondition, and the same records come from ordinary overrun deliveries.

    run (load average 16-19)          masked CPU   final upload                                     missing
    3.12 GAP=0     x3                 4.000 s      no upload at all (empty profile)               4.000 s  (3/3)
    3.13 GAP=0     x3                 4.000 s      empty                                            4.000 s  (3/3)
    3.14 GAP=0     x3                 4.000 s      empty                                            4.000 s  (3/3)
    3.11 GAP=0     x3                 4.000 s      empty, 3.5 s, empty                              4.0 / 0.5 / 4.0 s
    3.10 GAP=0     x3                 4.000 s      empty, empty, 1.5 s                              4.0 / 4.0 / 2.5 s
    every version GAP=0.1 (control)   4.000 s      ...;worker;deliver;pthread_sigmask = 4.000 s     0.000 s  (5/5)

Reproduced 16/16 GAP=0 runs on 3.10-3.14 (15 with 8 threads plus one with 4 threads; 14 lost everything, 2 lost
0.5 s / 2.5 s when a drain tick happened to land in the window). 6/6 controls were complete. Expected: 4.0 s on the deliver stack in both cases. With 4 threads x 0.5 s on 3.12:
GAP=0 -> empty upload, missing 2.000 s; GAP=0.1 -> 2.000 s.

## Natural load-dependent variant

    ~/signal-bug-hunt/findings/opus-1/014-shutdown-discards-undrained-ring-backlog/repro.sh 3.12

tail2.py (docker python:3.12.16-slim, capture server from ~/signal-bug-hunt/artifacts/harness-weights, upload_interval=60 so
the whole run is one final upload): 24 threads (Thread._bootstrap;Thread._bootstrap_inner;Thread.run;deep;busy_burn) run
hashlib.sha256 on a 1 MiB buffer (GIL released) at sample_rate=1000 for 2 s. Main then sums the workers' CPU clocks
(pthread_getcpuclockid) and immediately calls pyroscope.shutdown() while they are still busy; the workers stop after
shutdown() returns. "missing" = CPU burned before the shutdown() call minus the total weight of the upload (all samples,
including every [dropped: ...] pseudo-frame). Control STOP_FIRST=1: stop and join the workers, sleep 0.5 s, then shutdown().

## Observed (3.12, CTimer, 1000 Hz, 16-core host)

    run                    cpu_before_shutdown  upload total  missing
    busy, 24 threads #1    22.782 s             19.740 s      3.042 s (13.4%)
    busy, 24 threads #2    23.594 s             19.286 s      4.308 s (18.3%)
    busy, 24 threads #3    26.107 s             19.932 s      6.175 s (23.7%)
    busy, 24 threads #4    21.958 s             19.179 s      2.779 s (12.7%)
    busy, 16 threads #1/#2 24.873 / 24.582 s    19.498 / 19.852 s  5.375 s (21.6%) / 4.730 s (19.2%)
    control STOP_FIRST #1  23.329 s             23.311 s      0.018 s (0.1%)
    control STOP_FIRST #2  22.065 s             22.039 s      0.026 s (0.1%)

The only stacks in the uploads are Thread._bootstrap;Thread._bootstrap_inner;Thread.run;busy_burn (deep frames, one level)
and [dropped: contentions] (0.2-0.4 s, included in the totals). There is no [dropped: buffer_dropped] or any other
sample for the missing seconds. The upload total plateaus at ~19.2-20.0 s per 2 s whatever the CPU, which is the
sampler's drain throughput. The rest was still in the ring when the final upload was built and was thrown away.
Other versions, 16 threads: 3.14.10 23.032 s -> 18.833 s, missing 4.199 s (18.2%); 3.10.22 missing 1.042 s (5.0%);
3.11/3.13 runs on a busier host only reached 15-18 s CPU (below the drain cap) and lost 0.5% / -0.2%.

ITimer (same 16-thread workload): busy-through-shutdown missing 55.3%, STOP_FIRST control 45.0%. ITimer's baseline on
this VMware host is ~37-40% low for any workload (see 003), so the extra ~10 points is the tail loss.
PySpy has no ring and no tail loss, but with gil_only=False it over-reports GIL-free threads (31.5 s for 17.9 s of CPU at
100 Hz), so it is not a useful weight reference here.

Expected: CPU burned before shutdown() is in the final upload (as stacks or at least as [dropped: ...] weight), as in
the control. Reproduced 6/6 busy runs on 3.12 with >= 16 threads unpinned (12.7-23.7%), 2/2 controls clean. Not
reproduced when the process cannot produce more than ~6400 stacks/s (12 threads, or 16 threads pinned to 8 CPUs: <= 0.5%).

## Root cause

rust/src/pyroscope.rs:357-372 PyroscopeAgent::stop drops the terminate channel, so the agent thread takes the final
snapshot (rust/src/pyroscope.rs:288-289 -> Reporter::report -> ProfileBuffer::report, rust/src/signal_backend.rs:134-138)
from whatever the sampler thread has drained so far. Only afterwards does shutdown() call backend.shutdown_thread()
(rust/src/pyroscope.rs:237-245), whose sampler loop (rust/src/signal_backend.rs:49-66) exits without a final drain and
drops the session. The next SignalHandlerSession::start discards the leftovers (rust/src/signal_sampler.rs:113-116).
The drain is capped at MAX_DRAIN_STACKS=64 per 10 ms (rust/src/signal_sampler.rs:63 and the 10 ms sleep at signal_backend.rs:52), so under
load the ring (65536 slots, ~10,900 records for 5-frame stacks) holds seconds of samples. Those, and any drop counts
recorded after the final report, are lost without being counted. (Fix direction, not tested: stop the timer, drain the
ring and take drop counts before building the final profile.)

## Coordinator verification (opus-1)

Coordinator re-runs: the natural load-dependent repro.sh 3.12 did NOT reproduce at 04:04Z on the loaded host (workers got only 10-11.7 s CPU per 2 s, below the 6400 stacks/s drain cap; missing 0.5-0.7%, control 0.1%). The deterministic variant repro_deterministic.sh 3.12 2 at ~04:18Z reproduced in 1 of 2 GAP=0 runs (missing 4.000 of 4.000 s, empty upload; the other GAP=0 run was complete because a drain tick landed in the window), GAP=0.1 control complete (4.000 s). Subagent: 14/16 GAP=0 runs lost weight on 3.10-3.14, 6/6 controls clean. Real-world impact: whatever the sampler has not drained when shutdown() runs (at least the last <= 10 ms of samples, seconds under heavy load) is silently lost.

Commit tested: main 6efc471 (wheels ~/signal-bug-hunt/artifacts/wheels-6efc471). Reproducer scripts: ~/signal-bug-hunt/findings/opus-1/014-shutdown-discards-undrained-ring-backlog/.
