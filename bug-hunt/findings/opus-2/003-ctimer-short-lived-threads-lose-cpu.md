# 003 CTimer drops the sub-period remainder of every thread: short-lived threads lose most or all of their CPU

Severity: wrong-profile / missing-profile (silent).
Affected: SignalTimer.CTimer (Linux default), Python 3.10, 3.12, 3.14 (version independent). PySpy baseline not affected.
Commit tested: main 6efc471. Wheel: artifacts/pyroscope_io-1.4.0-cp3XX-*-manylinux2014_x86_64.whl. Images python:3.1x-slim.

## Reproducer
    ./003-ctimer-short-lived-threads-lose-cpu/run.sh      (PYVERS="3.10 3.12 3.14"; default runs all three)
Main thread keeps starting threading.Thread workers, 4 at a time, each burning CHURN_MS of its own CPU
(time.thread_time) in a pure-Python leaf churn_leaf and exiting, for 6 s at sample_rate=100 (period 10 ms). This is the
shape of thread-per-request servers (socketserver.ThreadingMixIn / http.server.ThreadingHTTPServer).
Expected CPU = sum of the workers' thread_time; profiled = sum of pprof values of stacks with leaf churn_leaf.

## Observed (3.12, run-output.txt; 3.10 and 3.14 same numbers in earlier runs: 3 ms -> 0.000, 20 ms -> 0.53)
    per-thread CPU   CTimer ratio   PySpy ratio
    3 ms             0.000          0.955      (5.8 s of CPU, zero samples)
    8 ms             0.000          0.951
    15 ms            0.650          0.963
    20 ms            0.531          0.911
    50 ms            0.790          0.901
The CTimer numbers follow floor(thread_cpu_after_arm / period) * period exactly: every thread loses its whole
remainder (on average half a period, all of it when the thread uses less than one period), a systematic downward
bias rather than sampling noise. ITimer gives 0.44-0.60 here (001 effects plus legit no_thread_state time).

## Root cause
CTimer::start (rust/crates/signal-timer/src/ctimer.rs) arms each new thread's CPU-clock timer with
it_value = interval, i.e. the first sample only after a full period of that thread's CPU. A thread that exits before
then is never sampled, and the partial period at every thread's exit is never accounted. Hypothesised fix:
randomise the first expiry uniformly in (0, interval] so the expected sample count equals cpu/period.

## Same root cause with long-lived, mostly idle threads
tools/run1.sh 3.12 many-1000 RATE=100 TIMER=ctimer WORKERS=py:2,sleep:1000 DUR=8 (1000 threads looping
time.sleep(0.05), 2 busy threads): the 1000 sleepers used 7.35 s of CPU in total (~7 ms each, under one period)
and got 0.000 s in the CTimer profile (busy threads 0.996). ITimer: 2.46 s; PySpy: 0.95 s. Over longer runs the loss
is bounded by one period per thread lifetime, but within an upload window a large pool of light threads is invisible.

## Coordinator verification (opus-2, 2026-12-03T03:55Z)
Re-ran run.sh with PYVERS=3.11 (python:3.11.18-slim, shared manylinux cp311 wheel of 6efc471); runs in
003-ctimer-short-lived-threads-lose-cpu/runs-verify-3.11/. Reproduced 1/1:
    per-thread CPU 3 / 8 / 15 / 20 / 50 ms: CTimer ratio 0.000 / 0.000 / 0.654 / 0.500 / 0.778
                                           PySpy  ratio 0.850 / 0.900 / 0.891 / 0.944 / 1.003
At 3 ms per thread, 5.77 s of real CPU produced zero samples.
