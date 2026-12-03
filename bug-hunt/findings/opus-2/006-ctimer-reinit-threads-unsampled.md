# 006 CTimer never samples threading.Thread threads after Py_FinalizeEx + Py_Initialize in an embedding process (thread hooks not reinstalled)

Severity: missing-profile (worker thread CPU silently absent, no [dropped] marker; configure() returns True).
Affected: Signal + SignalTimer.CTimer, CPython 3.10, 3.11, 3.12, 3.13 (python-build-standalone, libpython3.X.so embedded in a C
launcher). ITimer samples the same thread. 3.14: the second round already fails earlier (see caveat).
Commit tested: main 6efc471; wheels /home/user/signal-bug-hunt/artifacts/pyroscope_io-1.4.0-cp31X-cp31X-manylinux2014_x86_64.manylinux_2_17_x86_64.whl

## Reproducer

    /home/user/signal-bug-hunt/work/opus-2/envmatrix/006-ctimer-reinit-threads-unsampled/run.sh 3.12   # or 3.10 / 3.11 / 3.13; TIMER=ITimer for comparison

Host only (no docker). Uses uv's python-build-standalone CPython (UV_PYTHON_INSTALL_DIR defaults to ~/.cache/opus-2/envmatrix/uvpy,
already populated), installs the manylinux wheel in a venv, compiles embed.c against libpython3.X.so, and runs in ONE process:

    for round in 0, 1:  Py_Initialize(); run workload.py; Py_FinalizeEx();

workload.py calls pyroscope.configure(cpu_implementation=Signal, signal_timer=CTimer, sample_rate=100), runs
main: <module>;main;a;b;spin_main and a threading.Thread "worker-thread": Thread._bootstrap;_bootstrap_inner;run;worker_entry;c;d;spin_worker
for ~2 s of CPU each (time.thread_time measured in each thread), then pyroscope.shutdown().
check.py decodes the uploads (pprofdec.py) and compares complete root-to-leaf stacks and the sample count with
thread CPU * sample_rate (tolerance 25%; CTimer is normally within 1%).

## Observed (run-output-3.1X.txt)

    hook check (hookcheck.py, same launcher):
      round 0: configure True Thread._set_native_id = _install_stack_threads.<locals>._set_native_id pyroscope
      round 1: configure True Thread._set_native_id = Thread._set_native_id threading      <- hooks missing
    3.12 CTimer
      round 0  [main]   cpu=1.998s expected~200 samples; got 199, all on the expected stack
               [worker] cpu=2.005s expected~200 samples; got 200, all on the expected stack   PASS
      round 1  [main]   cpu=2.004s expected~200 samples; got 200                              
               [worker] cpu=2.009s expected~201 samples; got 0                                FAIL
    3.10 / 3.11 / 3.13 CTimer: identical picture (round 0 PASS, round 1 worker 0 samples). 4/4 versions, 1 run each,
    plus 2 earlier runs with the same result: 3.12 (2 rounds) and 3.10 with 3 rounds (rounds 1 and 2 both 0 worker samples).
    3.12 ITimer round 1: worker sampled (113 samples; ITimer undercounts by ~40% on this host for any process, see load/001),
    so only CTimer loses the thread.

## Root cause (verified by the hook check)

rust/src/signal_backend.rs threads::install (around line 216): `INSTALLED` is a process-wide OnceLock set on the first
install; when it is set and PROCESS_ID equals the current pid, install returns Ok without wrapping anything. After
Py_FinalizeEx + Py_Initialize the new interpreter has a fresh `threading` module whose Thread._set_native_id /
_delete are the originals (python/pyroscope/__init__.py _install_stack_threads), so new threads are never passed
to register_thread and never get a CTimer (rust/crates/signal-timer/src/ctimer.rs). The main thread is still sampled
because threads::attach arms the configure caller directly. The LIVE map also still holds thread ids of the
previous interpreter.

## Caveat

Re-initializing the interpreter with this extension loaded is fragile in general. On 3.14 the second round's
`import pyroscope` fails with "AttributeError: type object 'builtins.LineNo' has no attribute 'LastInstruction'" and
the process then segfaults (exit 139), with the default PySpy implementation too (PyO3 keeps module/type objects
from the finalized interpreter). Maintainers may decide re-initialization is unsupported. If so, configure() should
refuse it instead of returning True and silently profiling only the main thread.

## Expected

Either all threading threads are sampled in the new interpreter (reinstall the hooks when the `threading` module
differs from the hooked one), or configure() returns False / logs that re-initialization is unsupported.

## Coordinator verification (opus-2, 2026-12-03T04:06Z)
Re-ran ./run.sh 3.11 on the host (pbs 3.11 libpython embedded, manylinux cp311 wheel of 6efc471); reproduced 1/1
(run-output-verify-3.11.txt): round 0 worker 194/194 samples on the expected stack, round 1 worker 0 of ~193 expected,
hook check shows Thread._set_native_id unwrapped in round 1 while configure() returned True.
Severity: low / edge case. Re-initializing an interpreter with a PyO3 extension loaded may be considered unsupported
(3.14 crashes in round 1 even with PySpy). The Signal-specific part is that configure() reports success and silently
samples only the main thread.
