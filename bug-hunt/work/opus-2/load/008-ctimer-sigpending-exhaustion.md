# 008 Each CTimer thread permanently uses one RLIMIT_SIGPENDING slot; when the budget runs out, threads go unsampled silently and the app's own queued signals fail

Severity: missing-profile, low (needs a lowered or heavily used per-user RLIMIT_SIGPENDING; default here is 123800).
Affected: SignalTimer.CTimer (Linux default), tested on Python 3.12 (mechanism is the kernel's posix-timer sigqueue
preallocation, so it does not depend on the version). Commit tested: main 6efc471, wheel artifacts/pyroscope_io-1.4.0-cp312-*.whl,
image python:3.12.16-slim, docker --ulimit sigpending=N.

## Reproducer
    ./008-ctimer-sigpending-exhaustion/run.sh       (about 1 min; output in run-output.txt)
sigpend.py: N busy threading.Thread workers, each with its own leaf function leaf_i, CTimer at 100 Hz, enable_logging=True.
It prints /proc/self/status SigQ (signals queued for the real uid / limit) and can queue RT realtime signals to itself
(signal.pthread_kill(SIGRTMIN) while SIGRTMIN is blocked).

## Observed (run-output.txt; an earlier run with limit 64 and 100 threads: 48 WARN lines, 48 never-sampled threads)
    sigpending=1000000, 40 threads: SigQ 45 queued, 0 threads without samples (per-thread ratio min 0.90, median 0.96)
    sigpending=32,      40 threads: SigQ 32/32, 20 x "WARN Pyroscope::Signal > failed to start the timer of thread N:
                        Resource temporarily unavailable (os error 11)", 20 threads with zero samples (the same 20)
    sigpending=200, app queues 100 RT signals: with 0 profiled threads 100/100 succeed; with 150 profiled threads
                        only 37 succeed, then pthread_kill fails with EAGAIN
The WARN is printed only with enable_logging=True; by default the threads are just missing from the profile.
SigQ is counted per real uid across all of that user's processes (the 112-121 baseline here includes other uid-1000
processes on the host), so several profiled processes running as the same user share one budget.

## Root cause
signal-timer/src/ctimer.rs CTimer::start calls timer_create(SIGEV_THREAD_ID) for every registered thread. The kernel
preallocates a sigqueue for each posix timer and charges it to the user's RLIMIT_SIGPENDING for as long as the timer
exists, whether or not a signal is pending. Timer::thread_created returns the EAGAIN error, and
signal_backend.rs threads::register_thread / attach only log::warn it, so the thread is never sampled. Any other
consumer of that budget (queued realtime signals, sigqueue(), other processes' posix timers of the same uid) starts
failing once the profiler holds it.
