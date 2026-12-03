<!-- opus-1 finding 006-itimer-weight-lost-above-kernel-hz, promoted from ~/signal-bug-hunt/work/opus-1/weights/003-itimer-undercounts-above-hz (found by subagent opus-1-weights) -->

# ITimer silently undercounts CPU when sample_rate is above the kernel tick rate (one SIGPROF per tick, no overrun count)

Severity: wrong-profile (total weight far below real CPU; low severity because it needs sample_rate > CONFIG_HZ)
Affected: SignalTimer.ITimer on all CPython versions (tested 3.12); CTimer is correct. Host kernel 7.0, CONFIG_HZ=1000.
On distributions with CONFIG_HZ=250 (Debian, RHEL) the threshold would be 250 Hz (not verified, no such host here).
Commit tested: main 6efc471, wheels ~/signal-bug-hunt/artifacts/wheels-6efc471

## Reproduce

    ~/signal-bug-hunt/findings/opus-1/006-itimer-weight-lost-above-kernel-hz/repro.sh 3.12

weights.py with SPEC=mainpy: only the main thread runs, burning 3 s of pure-Python CPU in one function
(time.thread_time() measured), docker python:3.12.16-slim, captured and decoded uploads.

## Observed (profile total weight / measured thread CPU)

    rate   CTimer   ITimer
    100    0.997    0.600
    1000   1.000    0.625
    2000   1.000    0.305
    5000   1.000    0.122

The only stack in every profile is <module>;w99_py;make_worker.<locals>.run;burn_py (one stack, so the whole loss is weight).
The ITimer signal rate stays at ~600 per CPU-second whatever sample_rate is, while each sample is weighted
1e9/sample_rate ns, so the total shrinks in proportion to sample_rate above HZ.

Expected: total ~= 3.0 s CPU within sampling noise at every accepted sample_rate, or configure() rejecting/clamping a
rate the timer cannot deliver.

Plain C baseline on the same host (itimer.c: setitimer(ITIMER_PROF) vs a per-thread timer_create CPU timer counting
1 + si_overrun), 1 thread, 2 s CPU:

    itimer rate=100  ratio=0.680    ctimer rate=100  ratio=0.995
    itimer rate=1000 ratio=0.684    ctimer rate=1000 ratio=0.999
    itimer rate=2000 ratio=0.322    ctimer rate=2000 ratio=0.999 (signals=1400 overruns=2595)
    itimer rate=5000 ratio=0.134    ctimer rate=5000 ratio=0.999 (signals=1999 overruns=7997)

So the profiler reproduces the kernel's delivery exactly. The ~0.6-0.68 ratio at <=1000 Hz is a property of
ITIMER_PROF on this VMware guest (tick-sampled utime+stime) and is NOT claimed as an SDK bug here. The extra loss above
HZ is the reported issue.

Reproduced: 1/1 profiler run per rate plus 2 C baseline runs; ratios stable within ~0.05 across runs.

## Root cause

Kernel check_cpu_itimer() (kernel/time/posix-cpu-timers.c) sends at most one SIGPROF per timer check, advances expiry by
one interval, and the signal carries no overrun count. rust/src/signal_sampler.rs:31-40 (sample_count) gives every
non-SI_TIMER delivery a count of 1, and rust/src/signal_backend.rs:155-157 multiplies by period = 1e9/sample_rate
(rust/crates/pprof/src/lib.rs:179). rust/crates/signal-timer/src/itimer.rs:9-16 accepts any interval down to 1 us.
Nothing caps or warns about sample_rate for ITimer. CTimer is fine because it uses si_overrun (since 3370108).

## Coordinator verification (opus-1)

Re-ran repro.sh 3.12 at 03:53Z: ITimer profile/CPU ratio 0.710 (100 Hz), 0.618 (1000 Hz), 0.300 (2000 Hz), 0.123 (5000 Hz); CTimer 0.997-1.000; C baseline same pattern. Reproduced 1/1 by coordinator. Low severity: only for sample_rate above CONFIG_HZ with the non-default ITimer. The ~0.6-0.7 ITimer ratio at <= HZ also appears in plain C on this VMware host and is not claimed.

Commit tested: main 6efc471 (wheels ~/signal-bug-hunt/artifacts/wheels-6efc471). Reproducer scripts: ~/signal-bug-hunt/findings/opus-1/006-itimer-weight-lost-above-kernel-hz/.
