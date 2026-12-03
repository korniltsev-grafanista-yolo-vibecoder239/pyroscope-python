<!-- opus-1 finding 011-py314-subinterpreter-samples-dropped-and-split, promoted from ~/signal-bug-hunt/work/opus-1/resolve/004-subinterp-empty-and-split-stacks (found by subagent opus-1-resolve) -->

# 004: 3.14 subinterpreters: ~24% of create/close CPU dropped as resolve_error (Signal only); empty-stack samples and missing caller frames (Signal and PySpy)

Severity: missing-profile (low). CPython 3.14 (concurrent.interpreters), Signal CTimer and ITimer.
Commit main 6efc471, wheel ~/signal-bug-hunt/artifacts/wheels-6efc471/*cp314*.

## Reproduce
    ~/signal-bug-hunt/findings/opus-1/011-py314-subinterpreter-samples-dropped-and-split/run.sh
(python:3.14.10-slim, no network, artifacts/harness). repro.py on the main thread: ~1.5 s CPU of
`interpreters.create(); it.close()` in create_close(), then it.exec(src) burning 1.5 s in sub_hot (<script>:5).

## Observed (decoded totals, 3.14)
Signal CTimer (3.02 s total):
    1500000000 49.7%  <module> (<script>:6) ; sub_hot (<script>:5)
     700000000 23.2%  [dropped: resolve_error] (:0)
     320000000 10.6%  <EMPTY STACK: sample with no locations>
     ~400000000       subinterpreter-only importlib stacks, e.g. _find_and_load (<frozen importlib._bootstrap>:1371) ; ...
      10000000  0.3%  <module> (/w/repro.py:26) ; create_close (/w/repro.py:15) ; create (.../concurrent/interpreters/__init__.py:65)
Signal ITimer: same shape (resolve_error 24.5%, empty stack 11.2%).
PySpy (2.38 s): sub_hot 53.4%, empty stack 13.4%, subinterpreter importlib stacks ~33%, no resolve_error.
## Expected
- No [dropped: resolve_error]: those samples are valid subinterpreter importlib frames (PySpy shows them).
- Ideally every sample under `<module> (/w/repro.py:26) ; create_close (/w/repro.py:15|16)` or
  `<module> (/w/repro.py:28) ; run_sub (/w/repro.py:22)` (what the thread really runs); no empty stacks.
Reproduced 1/1 per config (3 configs) here, 3/3 repeat CTimer runs (resolve_error 20.9/20.7/22.6%, empty stacks 8.9/8.3/8.0%), plus 3 earlier runs of ../subinterp/subi2.py (create: 35% resolve_error
+ 19% empty; exec_pass: 57% + 17%; exec_import: 28% + 3.5%).

## Root cause (hypothesis)
- resolve_error: same mechanism as 003 - Interpreter.close() frees the subinterpreter's code objects before the
  resolver thread (10 ms period, rust/src/signal_backend.rs:51) reads the recorded addresses; check_type
  (rust/crates/python-resolve/src/lib.rs:108) then rejects them and the whole stack is dropped.
- empty stacks / missing caller frames (parity with PySpy, so not a regression): the unwinder walks only the
  thread state returned by PyGILState_GetThisThreadState (rust/crates/python-unwind/src/lib.rs:121-126); while
  the thread runs in a subinterpreter that is the subinterpreter's tstate, whose frame chain starts at the
  subinterpreter's first frame (or is empty during interpreter init/finalization), and an empty frame list is
  still published as a sample (lib.rs:101-107 handler -> record_stack with 0 frames).
Python-level views agree on the split: traceback.extract_stack() in the subinterpreter shows only its own frames.

## Coordinator verification (opus-1)

Re-ran run.sh at ~04:06Z (3.14.10): CTimer 23.2% [dropped: resolve_error] + 8.9% empty-stack samples, ITimer 18.8% + 10.4%; subinterpreter importlib stacks appear without the main-interpreter caller frames (create_close / run_sub). Reproduced 1/1 by coordinator. The resolve_error part shares the root cause of finding 010 (freed code objects before deferred resolution); the empty/split stack part matches PySpy behaviour (parity, not a Signal regression).

Commit tested: main 6efc471 (wheels ~/signal-bug-hunt/artifacts/wheels-6efc471). Reproducer scripts: ~/signal-bug-hunt/findings/opus-1/011-py314-subinterpreter-samples-dropped-and-split/.
