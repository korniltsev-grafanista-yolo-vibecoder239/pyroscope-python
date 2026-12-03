# 001 ITimer silently under-reports CPU time; at sample_rate above the kernel tick rate the loss is rate/HZ (up to 16x at 10 kHz)

Severity: wrong-profile (silent, no [dropped: ...] marker).
Affected: SignalTimer.ITimer on Linux, all tested Pythons (3.10, 3.12, 3.14; timer-level so 3.11/3.13 too). CTimer not affected.
Commit tested: main 6efc471. Wheel: /home/user/signal-bug-hunt/artifacts/pyroscope_io-1.4.0-cp3XX-*-manylinux2014_x86_64.whl.
Images: python:3.12.16-slim, python:3.14.10-slim (also 3.10.22-slim, same result). Host kernel 7.0.0-44-generic, CONFIG_HZ=1000, VMware guest.

## Reproducer
    ./001-itimer-undercounts-cpu/run.sh          # PYVERS="3.10 3.12 3.14" to change versions
One pure-Python busy thread (burn_py -> burn_py_leaf) runs 5 s; time.thread_time() of that thread is the expected CPU.
Profiled CPU = sum of pprof sample values (cpu/nanoseconds) of stacks containing burn_py_leaf across all uploads
(decoded from the raw push bodies by decode.py; all stacks are the full root-to-leaf
Thread._bootstrap;Thread._bootstrap_inner;Thread.run;worker;burn_py;burn_py_leaf, plus negligible [dropped: no_thread_state]).
Tolerance: +-3% (CTimer achieves 0.996-0.999).

## Observed (run-output.txt, 1 run each; repeated 2-3x earlier with the same picture)
    rate     CTimer ratio   ITimer ratio (3.12 / 3.14)
    100      0.996 / 0.998  0.602 / 0.620
    1000     0.999 / 0.997  0.581 / 0.820   (varies 0.58-0.97 between runs)
    5000     0.999 / 0.998  0.125 / 0.124
    10000    0.998 / 0.999  0.063 / 0.064
At 5000 Hz the ITimer profile shows 0.63 s of CPU for 5.0 s actually burned; at 10000 Hz 0.32 s.
The same numbers come out of a plain C program with setitimer(ITIMER_PROF) and a counting SIGPROF handler
(itimer_kernel_check.c, no pyroscope involved): signals/(cpu*rate) = 0.62, 0.64, 0.18, 0.06. So the profiler
records every signal it gets; the loss is in what ITIMER_PROF delivers, and the profiler weights every delivery as
exactly one period (signal_sampler.rs sample_count returns 1 when si_code != SI_TIMER).

## Root cause
- Kernel check_cpu_itimer() (kernel/time/posix-cpu-timers.c) runs from the tick, sends at most one SIGPROF per
  check and advances expires by one interval, with no overrun count. With interval < tick the expiry falls further
  behind and every tick yields one signal, so deliveries are capped at the tick rate while the profile multiplies
  each by 1e9/sample_rate (signal_backend.rs take_profile: value *= period). Profiled CPU = true CPU * HZ_eff/rate.
  On a HZ=250 kernel this starts at sample_rate > 250.
- The ~35-40% loss at 100 Hz (below HZ) is also present in the pure C check on this host; hypothesis: ITIMER_PROF
  counts tick-accounted utime+stime, which loses ticks on this oversubscribed VMware guest, while thread_time and
  CTimer use the precise sched clock (CPUCLOCK_SCHED). Possibly environment specific; the >HZ cap is not.
- CTimer is immune because timer_create posix CPU timers report si_overrun, which 3370108 adds to the count.

## Expected
Profiled CPU within a few % of measured thread CPU, or the loss made visible / sample_rate rejected or clamped for
ITimer above the tick rate. ITimer is the only Signal timer on macOS (default there) and selectable on Linux.

## Coordinator verification (opus-2, 2026-12-03T03:50Z)
Re-ran ./001-itimer-undercounts-cpu/run.sh with PYVERS=3.13 (python:3.13.18-slim, shared manylinux cp313 wheel of 6efc471);
outputs in 001-itimer-undercounts-cpu/runs-verify-3.13/. Reproduced 1/1 (on top of the sub-hunter's 3.10/3.12/3.14 runs):
    CTimer ratio 0.998 / 0.999 / 0.998 / 0.999 at 100 / 1000 / 5000 / 10000 Hz
    ITimer ratio 0.706 / 0.611 / 0.124 / 0.065 at 100 / 1000 / 5000 / 10000 Hz
    pure C setitimer check (no pyroscope): 0.756 / 0.790 / 0.124 / 0.064
Assessment: the sample_rate > kernel HZ case is deterministic and environment independent: ITIMER_PROF delivers at most one
signal per tick with no overrun count, and the profiler weights each delivery as 1e9/sample_rate ns, so profiled CPU =
true CPU * HZ/sample_rate, silently (no drop marker, sampleRate in the upload still claims the requested rate).
The 25-40% loss below HZ also appears in the pure C check and is likely specific to this VMware guest's tick accounting
(hypothesis); treat that part as environment-dependent.
