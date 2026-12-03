# 008 CTimer: threads whose timer_create fails (RLIMIT_SIGPENDING exhausted) are silently never sampled; the loss is invisible in the profile

Severity: missing-profile (no [dropped] marker; only a log::warn line that is visible only with enable_logging=True).
Affected: Signal + SignalTimer.CTimer (Linux). Tested CPython 3.12 (python:3.12.16-slim); the code path does not depend on
the Python version. ITimer is not affected (one process timer).
Commit tested: main 6efc471; wheel /home/user/signal-bug-hunt/artifacts/pyroscope_io-1.4.0-cp312-cp312-manylinux2014_x86_64.manylinux_2_17_x86_64.whl

## Reproducer

    /home/user/signal-bug-hunt/work/opus-2/envmatrix/008-ctimer-sigpending-threads-unsampled/run.sh    # N=200 DUR=12 LIMIT=64

manythreads.py (enable_logging=True, sample_rate=100) starts 200 threading threads. Each runs its own copy of
worker_spin, renamed worker_spin_<i> via code.replace, so every thread is identifiable in the profile. All threads spin
until a common deadline (12 s wall; the GIL shares the CPU) and measure their CPU with time.thread_time().
It runs as uid 4242 in docker with `--ulimit sigpending=64`. Every CTimer is a POSIX timer, and the kernel
preallocates one sigqueue entry per timer, counted against the per-user RLIMIT_SIGPENDING.
mtcheck.py decodes the upload and sums the samples of every worker_spin_<i> leaf (complete stacks
Thread._bootstrap;_bootstrap_inner;run;worker_spin_<i>). It lists threads with 0 samples and their measured CPU.

## Observed (run-output.txt; the same picture in 3 earlier runs, 4/4)

    ctimer, sigpending=64:  configure True; 137 "WARN Pyroscope::Signal > failed to start the timer of thread N:
                            Resource temporarily unavailable (os error 11)"
                            threads with 0 samples: 137 of 200, measured CPU 8.89 s (~889 samples expected)
                            threads with samples: 63, 90.9% of their expected samples
                            total 29.5% of expected; no [dropped: ...] sample in the profile
    itimer, sigpending=64:  threads with 0 samples: 6 of 200 (0.25 s CPU); all others sampled
                            (ITimer total 50% because of the host-kernel ITIMER_PROF undercount, see load/001)
    ctimer, default limit (123800): 0 of 200 threads without samples, 93.8% of expected

The 137 threads that failed timer_create (the main thread plus 63 workers got the 64 entries) get no samples at
all. Their 8.9 s of CPU vanishes from the profile, and nothing in the uploaded data says so.

## Root cause

rust/src/signal_backend.rs:201 (register_thread) and :273 (attach) only `log::warn!` the timer_create error from
signal_sampler::thread_created (rust/crates/signal-timer/src/ctimer.rs `SYS_timer_create` -> EAGAIN). There is no
retry, no fallback, and no counter feeding the [dropped: ...] samples that record_dropped_stacks (signal_backend.rs:116)
emits for other loss reasons. With logging disabled (the default), the loss is completely silent.
If the configure caller's own timer fails, configure() returns False (clean). Only later threads are affected.

## Realism

The pending-signal count is per user (per user namespace), across all processes of that uid, and each live CTimer
thread holds one entry. A small explicit limit (systemd LimitSIGPENDING, docker/k8s ulimits), or many processes
times many threads under one uid (e.g. all non-userns containers running as the same uid on a node), reaches it.
The default here is 123800.

## Expected

A thread whose timer cannot be created should at least be counted in the profile as a dropped reason (e.g.
[dropped: ...] marker; the thread CPU cannot be known without a timer, but the thread count can), and/or logged at error level regardless of
enable_logging, so missing threads are visible.

## Coordinator verification (opus-2, 2026-12-03T04:18Z)
Re-ran run.sh with IMG=python:3.14.10-slim and the cp314 manylinux wheel; reproduced 1/1 (run-output-verify-3.14.txt):
    CTimer sigpending=64: 137 timer_create EAGAIN warnings, 137 of 200 threads with 0 samples (9.31 s CPU, ~931 samples
    expected), total 30.4% of expected, no [dropped: ...] marker; configure() returned True.
    ITimer sigpending=64: 8 of 200 threads unsampled (0.28 s CPU), the usual ITimer undercount (001).
    CTimer default limit: 0 of 200 threads unsampled, 91.9%.
Severity: missing-profile, environment-dependent (needs a low per-user RLIMIT_SIGPENDING or many CTimer threads per uid).

## Second reproducer and additional impact (sub-hunter opus-2-load, independently found; coordinator re-ran it 1/1 at 04:39Z)
008-ctimer-sigpending-threads-unsampled/load-rt-signals-repro/run.sh (python:3.12.16-slim, docker --ulimit sigpending=N):
    sigpending=32, 40 busy threads: SigQ 32/32, 20 timer_create EAGAIN warnings, the same 20 threads have zero samples.
    sigpending=200, app queues 100 realtime signals to itself (SIGRTMIN blocked, signal.pthread_kill):
        0 profiled threads -> 100/100 queued; 150 CTimer-profiled threads -> only 37 queued, then
        "pthread_kill failed [Errno 11] Resource temporarily unavailable".
So every CTimer thread permanently holds one per-user pending-signal slot (kernel preallocates a sigqueue entry per POSIX
timer), which both loses profiler threads silently and makes the application's own sigqueue/pthread_kill of RT signals fail.
