# 006 Samples of freed (exec/compile-generated) code are resolved as a different function that never ran

Severity: wrong-profile (misattribution; no marker). Affected: Signal profiler (deferred resolution), CTimer tested,
Python 3.10, 3.12, 3.14. Commit tested: main 6efc471, wheel artifacts/pyroscope_io-1.4.0-cp3XX-*-manylinux2014_x86_64.whl,
images python:3.10.22-slim, 3.12.16-slim, 3.14.10-slim.
Note: AGENTS.md says fault recovery "does not guarantee object identity"; this report shows the user-visible
consequence on a plain workload, so the coordinator may classify it as a known limitation.

## Reproducer
    ./006-freed-code-object-resolved-as-other-function/run.sh      (about 1.5 min; output in run-output.txt)
reuse.py: 2 "hot" threads loop { exec() a fresh function hot_<k>_<n>, call it for 2 ms of CPU, drop it } so its code
object is freed; 2 "cold" threads loop { exec() a function cold_<k>_<n> that is never called, drop it }, which reuses
the freed code-object memory. A frame named cold_<k>_<n> can never be on a real stack.
analyze_reuse.py decodes every upload and counts stacks containing a cold_<k>_<n> frame (full stacks printed).

## Observed (run-output.txt; earlier runs gave 15 / 19 / 4 and 235 under load)
    py3.10: hot_loop -> hot_*: 399 samples, hot_loop -> cold_*: 15, total stacks with a cold_* frame: 18
    py3.12: 420 vs 10 ; 10
    py3.14: 389 vs 4 ; 4   (plus 10 [dropped: resolve_error])
    py3.12 with 16 GIL-released hash threads at 2000 Hz: 7126 vs 191 (2.6%)
Example full stacks (3.12):
    Thread._bootstrap;Thread._bootstrap_inner;Thread.run;hot_loop@reuse.py:16;cold_1_41783@<string>:4
3.10 also shows the exec'd <module> code misresolved:
    _bootstrap;_bootstrap_inner;run;cold_loop@reuse.py:21;cold_0_50282@<string>:1   (should be <module>)
So 1-4% of the samples in short-lived generated code are attributed to an unrelated function (name, file and line
from the other code object). Undetectable cases (resolved to another hot_* function) come on top.

## Root cause
The SIGPROF handler records only the PyCodeObject address and instruction pointer (python-unwind Frame{code, instr});
names and lines are resolved later on the sampler thread (signal_backend.rs loop, every 10 ms, longer under backlog,
see 005). rust/crates/python-resolve/src/lib.rs resolve_stack only checks that the address still has
ob_type == PyCode_Type (check_type) and then reads co_qualname/co_filename/linetable. If the code object was freed and
the same pymalloc block now holds another code object, the sample is silently attributed to that one. Hypothesised
mitigations: capture an identity check in the handler (e.g. co_qualname/co_filename pointers or a hash/version field
read at sample time and compared at resolve time), or keep code objects alive until resolution.

## Baselines (3.12, same reuse.py)
    PySpy (IMPL=pyspy):     hot_loop -> hot_*: 413, stacks with a cold_* frame: 0
    Signal ITimer:          255 vs 6   (same misattribution with the other timer)

## Re-run of the packaged run.sh (run-output.txt now holds this run)
    3.10: 325 vs 16 (18 stacks with a cold_* frame) ; 3.12: 363 vs 15 ; 3.14: 339 vs 6 ; 3.12 under load: 3051 vs 31
    PySpy: 406 vs 0 ; ITimer: 209 vs 4.   Reproduced in 4/4 full runs on every version tested.
