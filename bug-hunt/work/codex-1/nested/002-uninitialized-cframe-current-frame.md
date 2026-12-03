# 002 Unwinder follows the uninitialized cframe.current_frame when SIGPROF lands in the _PyEval_EvalFrameDefault prologue (ASAN stack-use-after-return, 3.12)

Severity: ASAN (stack-use-after-return reported by kindasafe's ASAN poisoned-load check in pyroscope_python_unwind::unwind_thread). Release impact not demonstrated.
Affected: CPython 3.12 confirmed (ASAN image), both SignalTimer.CTimer and SignalTimer.ITimer. 3.11 has the same CPython ordering (source only, no ASAN 3.11 image, hypothesis).
Not affected: 3.10 (no cframe) and 3.14 (3.13+ publishes tstate->current_frame after the entry frame is initialized): ASAN 0/3 runs each with the same workload.
Commit tested: main 6efc471. Images pyroscope-python-asan:3.12/3.10/3.14 with artifacts/asan-3.X wheels; ASAN_OPTIONS=detect_leaks=0:handle_segv=0:handle_sigbus=0.

## Reproducer
002-uninitialized-cframe-current-frame/run.sh [PYVER=3.12] [TIMER=CTimer] [RUNS=5]   (repro.py next to it; SECS=10, RATE=10000 default)
repro.py: 5 threads doing sorted(data, key=f) and list(map(g, data)) (C -> Python calls, each entering _PyEval_EvalFrameDefault), Signal profiler at 10 kHz,
unreachable server. NOPROF=1 runs the same workload without the profiler.

## Observed
- 3.12 CTimer: 4/4 runs abort with 1 ASAN report each; 3.12 ITimer: 4/4. Also hit by accident in a SIGUSR1-storm run (runs/fail-usr1-ITimer-1-1.log), where SIGPROF interrupted
  CPython's C signal handler that had interrupted the same prologue.
- NOPROF=1 on 3.12: 0/2 reports. 3.10 and 3.14 with profiler: 0/3 each.
- Report (asan-report-312.txt):
    ERROR: AddressSanitizer: stack-use-after-return ... READ of size 8 ... thread T7
    #0 pyroscope_python_unwind::unwind_thread  #1 pyroscope_python_unwind::handler  #2 _native::signal_sampler::signal_handler  #3 libc (signal frame)
    #4 _PyEval_EvalFrameDefault Python/ceval.c:705:41   <- interrupted here
    #5 _PyObject_VectorcallTstate  #6 map_next ...
    Address is located in stack of thread T7 at offset 376 in frame _PyEval_EvalFrameDefault ceval.c:657: [368, 448) 'entry_frame'
  i.e. the unwinder read the `previous` field (offset 8) of the entry_frame of an _PyEval_EvalFrameDefault invocation that had already returned.
- Release 3.12 (1 kHz CTimer, ~7.5 s CPU, decoded with artifacts/harness): no visibly wrong stacks; in release the uninitialized slot usually still holds
  the value of the previous call at the same stack depth, which happens to match. Garbage pointers are read under kindasafe, so no crash was seen.

Expected: the unwinder only reads initialized, live frames (asan.md: no ASAN reports).

## Root cause
CPython 3.12 Python/ceval.c (3.12 branch): line 687 `tstate->cframe = &cframe;` publishes the new on-stack _PyCFrame, but `cframe.current_frame = frame;`
is only written at line 707 (after entry_frame setup, 697-706). For those instructions cframe.current_frame is uninitialized C stack memory.
3.11 ceval.c: `tstate->cframe = &cframe;` at 1662, `cframe.current_frame = frame;` at 1667 (same window, shorter).
python-unwind current_frame() (rust/crates/python-unwind/src/lib.rs:204-208) reads tstate->cframe (layout::THREAD_FRAME) and then cframe->current_frame
(layout::CFRAME_FRAME) on 3.11/3.12 and walks it. The crate docs say active-frame ownership is "a runtime assumption, not a proof for every CPython
interruption point"; this is a concrete interruption point where it does not hold.
Possible mitigation (hypothesis): on 3.11/3.12 validate that cframe->current_frame is non-null and that walking reaches the previous cframe's
current_frame, or read tstate->cframe->previous->current_frame when the current one does not look initialized; with ASAN builds this is otherwise
a guaranteed report under C->Python call heavy load.
