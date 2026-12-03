# 004 Signal profiler silently ignores gil_only (default True) and profiles threads that do not hold the GIL

Severity: wrong-profile (API semantics; low). Affected: ProfilerImplementation.Signal, both timers, all versions
(the flag is never passed to the Signal backend). Commit tested: main 6efc471, wheel artifacts/pyroscope_io-1.4.0-cp312-*.whl,
image python:3.12.16-slim.

## Reproducer
    ./004-signal-ignores-gil-only/run.sh
Thread A burns pure Python (holds the GIL), thread B loops hashlib.sha256(8 MiB) which releases the GIL.

## Observed (3.12, 1 run each; Signal numbers identical in a second run)
    Signal CTimer gil_only=True : hash 2.61 s of 2.62 s CPU (0.996), py 0.999
    Signal CTimer gil_only=False: hash 0.999, py 0.998
    PySpy         gil_only=True : hash 0.04 s of 2.30 s (0.017), py 1.019
    PySpy         gil_only=False: hash 1.036, py 1.005
The hash stack in the gil_only=True Signal profile is the full
    Thread._bootstrap;Thread._bootstrap_inner;Thread.run;worker;burn_hash
so the profile contains a thread that never held the GIL, which gil_only=True (the configure() default) excludes.

## Root cause
python/pyroscope/__init__.py passes gil_only to initialize_agent; rust/src/lib.rs uses it only in py_spy::Config.
signal_sampler::Config has no such field and the SIGPROF handler unwinds whatever thread the timer interrupts.
initialize_agent rejects the other unsupported Signal option (oncpu=False -> "the Signal CPU profiler supports only
oncpu=True") but accepts gil_only=True silently, so switching cpu_implementation changes what is profiled without
any warning. Either honour it, reject/warn when gil_only=True, or document that Signal always means gil_only=False.

## Coordinator follow-up: zlib, off-CPU sleep, oncpu=False (run_zlib_sleep.sh, run_zlib_sleep-output.txt)
gil_only=True, 4 threads for 6 s at 100 Hz: pure Python (GIL holder), hashlib.sha256(8 MiB) and zlib.compress(4 MiB)
(both release the GIL and stay on the CPU), and a time.sleep(0.05) loop (off the CPU). Ratio = profiled / thread CPU:
    py3.12 Signal CTimer: py 0.996, hash 0.998, zlib 0.998, sleep 0 samples (0.005 s CPU)
    py3.12 Signal ITimer: py 0.631, hash 0.527, zlib 0.634, sleep 0   (lower overall because of 001)
    py3.12 PySpy:         py 1.008, hash 0.012, zlib 0.039, sleep 0
    py3.14 Signal CTimer: py 0.999, hash 0.998, zlib 0.996, sleep 0
    py3.14 PySpy:         py 1.092, hash 0.000, zlib 0.048, sleep 0
So with gil_only=True the Signal profiler samples every on-CPU thread, whether or not it holds the GIL, and samples
nothing that is off the CPU (sleep). PySpy with the same setting drops the threads that are not holding the GIL.
The same result came out in 2 runs on 3.12 and 3.14 (an earlier run on a busy host gave the same ratios).

oncpu=False with Signal is not a bug, so it is not part of this finding: configure() returns False for both timers,
raises nothing and uploads nothing. The reason ("the Signal CPU profiler supports only oncpu=True") is printed only
when enable_logging=True; with the default enable_logging=False, the False return value is the only thing the
application sees. That matches the refusal coded in lib.rs.
