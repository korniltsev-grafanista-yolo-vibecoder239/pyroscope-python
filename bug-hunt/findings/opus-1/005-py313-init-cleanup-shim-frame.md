<!-- opus-1 finding 005-py313-init-cleanup-shim-frame, promoted from ~/signal-bug-hunt/work/opus-1/resolve/001-init-shim-frame (found by subagent opus-1-resolve) -->

# 001: spurious `__init__ (__init__:0)` frame (CPython init-cleanup shim) under every specialized class instantiation on 3.13/3.14

Severity: wrong-profile (low/medium). Extra internal frame in very common stacks (any `Cls(...)` call site
with a Python `__init__` after warm-up), splitting flamegraph nodes and showing a fake file `__init__` line 0.
Affected: CPython 3.13 and 3.14, Signal CTimer and ITimer. NOT affected: 3.10, 3.11, 3.12.
PySpy implementation shows the same extra frame (parity, so not a regression vs PySpy).
Commit tested: main 6efc471, wheels ~/signal-bug-hunt/artifacts/wheels-6efc471/.

## Reproduce
    ~/signal-bug-hunt/findings/opus-1/005-py313-init-cleanup-shim-frame/run.sh 3.12 3.13 3.14
(uses ~/signal-bug-hunt/artifacts/harness/run.sh: python:3.X-slim docker, no network, capture server, decoder)
repro.py warms up `make()` 10 times (CALL specializes to CALL_ALLOC_AND_ENTER_INIT on 3.13+), then
burns 3 s CPU on one line inside `Hot.__init__` and prints CPython's own view of the stack.

## Observed (decoded profile, complete stacks, weight)
    == 3.13 signal-ctimer
    CPython view: <module> (/w/repro.py:20) ; make (/w/repro.py:15) ; __init__ (/w/repro.py:11)
    2990000000 100.0%  <module> (/w/repro.py:20) ; make (/w/repro.py:15) ; __init__ (__init__:0) ; Hot.__init__ (/w/repro.py:12)
    == 3.13 signal-itimer   ... same stack (1830000000, 100%)
    == 3.14 signal-ctimer   ... same stack (2980000000, 100%)
    == 3.14 signal-itimer   ... same stack (1810000000, 100%)
    == 3.13 / 3.14 pyspy    ... same extra frame
## Expected (as on 3.12, and as CPython's traceback/sys._getframe report)
    <module> (/w/repro.py:20) ; make (/w/repro.py:15) ; Hot.__init__ (/w/repro.py:12)   100%
Reproduced 6/6 runs on 3.13/3.14 (2 timers + PySpy each), 0/3 on 3.12. Also seen in the gt.py matrix
(scenario init_specialized) on every 3.13/3.14 run.

## Root cause (hypothesis, partly verified)
inspect_shim.py (ctypes, 3.13/3.14) shows the frame below `Hot.__init__` has owner 0 (FRAME_OWNED_BY_THREAD)
and executable = a code object with co_name='__init__', co_qualname='__init__', co_filename='__init__',
co_firstlineno=0: CPython's `_Py_InitCleanup` shim pushed by CALL_ALLOC_AND_ENTER_INIT (it runs
EXIT_INIT_CHECK after __init__ returns). CPython hides it because its frame iteration skips
"incomplete" frames (`_PyFrame_IsIncomplete`: instr_ptr < code + _co_firsttraceable), not by owner.
rust/crates/python-unwind/src/lib.rs walk() (lines ~216-247) skips only by owner
(SKIP_OWNERS = CSTACK on 3.12/3.13, CSTACK|INTERPRETER on 3.14, lib.rs:53-57), so the shim is recorded and
resolved like a normal frame. A fix would skip incomplete frames the way CPython does (or skip this shim).

## Coordinator verification (opus-1)

Re-ran run.sh 3.12 3.13 3.14 at 03:52Z: 3.13 and 3.14 (CTimer, ITimer, PySpy) all show the extra __init__ (__init__:0) frame on 100% of weight; 3.12 does not. Reproduced 1/1 by coordinator (subagent 6/6). PySpy shows it too, so this is shared with the default implementation, not a Signal regression.

Commit tested: main 6efc471 (wheels ~/signal-bug-hunt/artifacts/wheels-6efc471). Reproducer scripts: ~/signal-bug-hunt/findings/opus-1/005-py313-init-cleanup-shim-frame/.
