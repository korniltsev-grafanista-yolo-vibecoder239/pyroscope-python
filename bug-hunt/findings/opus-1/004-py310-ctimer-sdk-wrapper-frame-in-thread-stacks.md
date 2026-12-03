<!-- opus-1 finding 004-py310-ctimer-sdk-wrapper-frame-in-thread-stacks, promoted from ~/signal-bug-hunt/work/opus-1/pprof/002-py310-ctimer-injects-sdk-thread-frame (found by subagent opus-1-pprof) -->

# 002: On CPython 3.10 with SignalTimer.CTimer, every threading.Thread stack contains an extra SDK frame _bootstrap_inner (pyroscope/__init__.py)

Severity: wrong-profile (low: one injected frame per thread stack, but it touches 100% of non-main-thread samples).
Affected: CPython 3.10 only, Signal with SignalTimer.CTimer (the Linux default timer). Not ITimer, not PySpy, not 3.11+.
Tested commit: main 6efc471, wheel ~/signal-bug-hunt/artifacts/wheels-6efc471/pyroscope_io-1.4.0-cp310-*.whl.

## Reproduce
    ~/signal-bug-hunt/findings/opus-1/004-py310-ctimer-sdk-wrapper-frame-in-thread-stacks/repro.sh
This runs threads.py (one threading.Thread burning 1.5 s CPU in work() -> burn_until()) in python:3.10.22-slim and python:3.11.18-slim,
with Signal/CTimer, Signal/ITimer and PySpy, and the capture server in the container. check.py prints every complete root-to-leaf stack.

## Observed (repro-output.txt), CPython 3.10, Signal CTimer
    1170ms 80.1%  _bootstrap(threading.py:973) ; _bootstrap_inner(pyroscope/__init__.py:233) ; _bootstrap_inner(threading.py:1016) ; run(threading.py:953) ; work(workload.py:5) ; burn_until(common.py:21)
     290ms 19.9%  (same, burn_until line 22)
    share of weight whose stack contains a pyroscope/__init__.py frame: 100.0%
## Expected (CPython 3.10 Signal ITimer and PySpy on the same workload, and 3.11 CTimer)
    _bootstrap(threading.py:973) ; _bootstrap_inner(threading.py:1016) ; run(threading.py:953) ; work(workload.py:5) ; burn_until(common.py:21)   ~80%
    (same, line 22)                                                                                                                           ~20%
    share with a pyroscope/__init__.py frame: 0.0%
Reproduced in 2/2 runs (one ad-hoc run plus the repro.sh run).

Effect: on 3.10 every thread flamegraph gets an SDK node in the middle of the threading bootstrap. On 3.10 the name is co_name, so it shows as a
second `_bootstrap_inner`, in a different file. The same service's profiles also differ structurally between CTimer and ITimer/PySpy
and between 3.10 and 3.11+, which breaks diff views and the merging of stacks across a fleet with mixed versions or implementations.

## Root cause
python/pyroscope/__init__.py:227-238 (_install_stack_threads, the `else` branch for Python < 3.11; wrapper defined at :232-235, installed at :238) replaces Thread._bootstrap_inner with a
Python wrapper `_bootstrap_inner(self, *args, **kwargs)` (its frame sits at line 233, the call to the original) so it can unregister the thread on exit. The wrapper's frame stays on the
stack for the whole life of every thread started after configure(). The Signal unwinder (rust/crates/python-unwind walk) reports it like any other
Python frame. The hooks are installed only for CTimer (rust/src/lib.rs:237-243), which is why ITimer and PySpy do not show it. Once installed, the wrapper
also stays for the rest of the process, after shutdown() too.

## Coordinator verification (opus-1)

Re-ran repro.sh at 03:53Z: 3.10 CTimer 100% of thread weight has the extra _bootstrap_inner(pyroscope/__init__.py:233) frame; 3.10 ITimer, 3.10 PySpy and 3.11 all timers have 0%. Reproduced 1/1 by coordinator (subagent 2/2). Reproducer depends on the subagent harness at ~/signal-bug-hunt/work/opus-1/pprof/harness (copied into this finding dir as harness/, but harness/run.sh mounts the work-dir copy).

Commit tested: main 6efc471 (wheels ~/signal-bug-hunt/artifacts/wheels-6efc471). Reproducer scripts: ~/signal-bug-hunt/findings/opus-1/004-py310-ctimer-sdk-wrapper-frame-in-thread-stacks/.
