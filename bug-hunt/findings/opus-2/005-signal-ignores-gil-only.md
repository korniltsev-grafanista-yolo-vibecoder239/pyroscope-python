# 005 Signal profiler silently ignores gil_only (default True) and profiles threads that do not hold the GIL

Severity: wrong-profile (API semantics; low). Affected: ProfilerImplementation.Signal, both timers, all versions
(the flag is never passed to the Signal backend). Commit tested: main 6efc471, wheel artifacts/pyroscope_io-1.4.0-cp312-*.whl,
image python:3.12.16-slim.

## Reproducer
    ./005-signal-ignores-gil-only/run.sh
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

## Coordinator verification (opus-2, 2026-12-03T03:59Z)
Re-ran run.sh with PYVERS=3.14 (python:3.14.10-slim, manylinux cp314 wheel of 6efc471); reproduced 1/1
(run-output-verify-3.14.txt): Signal CTimer gil_only=True profiles the GIL-released hashlib thread at 0.994 of its CPU
(gil_only=False 0.996), while PySpy gil_only=True gives 0.021 and gil_only=False 0.951. ITimer behaves like CTimer
apart from the 001 undercount. Severity low: option silently ignored rather than rejected like oncpu=False.
