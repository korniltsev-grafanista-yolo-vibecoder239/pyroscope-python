# 003 shutdown() discards every sample still in the signal ring buffer (last <=10 ms, plus any drain backlog), uncounted

Severity: missing-profile. Samples are silently lost: they appear neither as stacks nor as [dropped: ...].
Affected: Signal, CTimer and ITimer; CPython 3.14 tested (backend code is version independent). Commit tested: 6efc471.
Impact: every shutdown (including the atexit hook at process exit, and every stop/restart cycle) loses the samples recorded
since the last 10 ms drain; under GIL-free CPU load (C extensions releasing the GIL: hashlib, zlib, numpy...) producers outrun
the bounded drain (64 stacks per 10 ms) and the whole backlog sitting in the ring is lost at shutdown.

## Reproducer

    cd 003-shutdown-loses-undrained-samples && ./run.sh     # python:3.14.10-slim + artifacts/wheels-6efc471 (release cp314)

repro.py MODE=tail: 100 x { configure(rate=1000); burn 20 ms thread CPU; [sleep SLEEP]; shutdown() }, one thread.
repro.py MODE=backlog: 12 threads in hashlib.sha256(1 MiB) (GIL released), one 3 s session at 1000 Hz, docker --cpus=12;
shutdown() while the load continues, vs control DRAIN_FIRST=3 (stop load, idle 3 s, then shutdown).
Expected value = measured thread CPU (tail) or process CPU during the session (backlog); reported = sum of all decoded pprof
sample values incl. [dropped: *]. Tolerance: CTimer per-session phase can lose < 1 period (1 ms of 20 ms = 5%).

## Observed (run1/run2, decoded pushes)

    tail CTimer SLEEP=0     expected 2.00s reported 0.95s ratio 0.47     (earlier runs 0.60, 0.69)
    tail CTimer SLEEP=0.05  expected 2.00s reported 1.87s ratio 0.93     (earlier 0.93)
    tail ITimer SLEEP=0     ratio 0.42 ; SLEEP=0.05 ratio 0.54  (ITimer baseline on this host is ~0.70: raw setitimer(ITIMER_PROF)
                             delivers only 70% of ticks even without pyroscope, see notes.md)
    backlog CTimer no drain        expected 34.52s reported 29.81s (incl. dropped 0.41s contentions) ratio 0.86   (earlier 0.87)
    backlog CTimer DRAIN_FIRST=3   expected 15.34s reported 15.32s ratio 1.00
    run2 (host heavily loaded, workers got only 10.36 CPU-s in 3 s = ~3.5 cores): tail CTimer 0.56 vs 0.93, ITimer 0.40 vs 0.53,
    backlog no-drain 0.99 (not reproduced: producers ~3500 stacks/s stayed below the ~6400 stacks/s drain ceiling).
    Tail part: reproduced 4/4 runs (CTimer). Backlog part: reproduced 2/3 runs, needs >~6.4 cores of GIL-free CPU
    (run it on an idle host; check that expected_cpu is ~34 s).

The only difference between the pairs is whether the sampler thread got to drain the ring before shutdown().

## Root cause

rust/src/signal_backend.rs:44-60: the sampler thread loop is `while running { sleep(10ms); lock; session.drain(...) }` and drain()
is bounded to MAX_DRAIN_STACKS=64 records per wakeup (rust/src/signal_sampler.rs:60,147-166). shutdown_thread()
(signal_backend.rs:80-88) stores running=false and joins; after the loop exits the thread drops the session (stops the timer)
without a final drain. rust/src/pyroscope.rs:237-262 PyroscopeAgent::shutdown calls backend.shutdown_thread() before the final
SessionSignal::Kill snapshot, so the final profile is built from what was drained before. Whatever is left in the ring is
discarded by the next SignalHandlerSession::start ("Discard what a previous session left behind", signal_sampler.rs:111-115),
and never added to METRICS drop counts.
Fix idea: after stopping the timer, drain until Empty before the final report (and/or count discarded records).
