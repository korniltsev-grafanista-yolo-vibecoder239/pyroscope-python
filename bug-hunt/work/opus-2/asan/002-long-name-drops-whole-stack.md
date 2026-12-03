# 002 A single frame whose qualname exceeds 4096 characters drops the entire stack (all frames) as [dropped: resolve_error]

Severity: missing-profile (low; requires a >4096-char co_qualname or co_filename, e.g. generated code / exec with long names).
Affected: Signal, CTimer (ITimer same code path), CPython 3.14 tested; resolver code is version independent.
Commit tested: 6efc471. Reproduced 2/2 runs.

## Reproducer

    cd 002-long-name-drops-whole-stack && ./run.sh     # python:3.14.10-slim + artifacts/wheels-6efc471 (release manylinux cp314)

longname.py exec()s `def f<x*(LEN-1)>()` which burns 3 s of thread CPU, called from caller() at module level.

## Observed (decoded pprof, complete stacks)

    Signal LEN=4096: 100.0% <module>;caller;f<x*4095>
    Signal LEN=4097: 100.0% [dropped: resolve_error]        <- <module> and caller are lost too
    PySpy  LEN=4096: 100.0% <module>;caller                 (baseline: py-spy drops only the leaf, even at 4096)
    PySpy  LEN=4097: 100.0% <module>;caller

Expected: the sample keeps its other frames (e.g. truncate the long name, or drop/replace only that frame).

## Root cause

rust/crates/python-resolve/src/strings.rs:5-6,19-21: MAX_STRING_CHARS = 4096 and read() returns Error::Length for longer
strings; rust/crates/python-resolve/src/lib.rs:105-140 resolve_stack propagates the first frame error with `?` and discards
the whole stack ("Discard the entire stack"), counting it under resolve_error. Same applies to co_filename.
Baseline py-spy has its own (different) limit, so this is a behaviour difference, not a regression vs py-spy's output.
