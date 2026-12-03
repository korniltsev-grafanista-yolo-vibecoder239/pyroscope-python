# 002: generator creation at a data-stack chunk boundary: unwinder reads the chunk RETURN_GENERATOR just freed (ASAN heap-use-after-free; sample loss)

Severity: ASAN (heap-use-after-free READ in pyroscope_python_unwind::unwind_thread, aborts the process; breaks the asan.md rule)
+ missing-profile (release builds drop the samples as [dropped: read_errors]). Not a release crash: kindasafe recovers the fault.
Affected: CPython 3.12, CTimer and ITimer (ASAN: 3/3 runs, abort after 5-7 s; release: 1.3% of samples dropped as read_errors);
CPython 3.11 release: 1.0% read_errors with the same workload (no 3.11 ASAN image). 3.13 release: 0 read_errors;
3.14 ASAN: no report in 100 s (only the known F1 resolver report at exit in another run). Commit tested: main 6efc471.
Distinct from F1 (resolver, freed code objects) and from 001 (eval-loop prologue window): this is the signal-time unwinder reading a freed
CPython data-stack chunk.

## Reproduce
`002-return-generator-freed-chunk/run.sh` (asan: pyroscope-python-asan:3.12 + artifacts/asan-3.12 wheel, --ulimit nofile=65536;
release: artifacts/wheels-6efc471 in python:3.1X-slim through artifacts/harness capture server).
w/chunkgen.py: `at_depth(d)` recurses d frames, then calls the generator function `genf(...)` 200 times (creating and discarding
a generator), for d in 0..699, at 5 kHz. At some depth genf's frame is the first frame of a new 16 KiB data-stack chunk.
Baseline: the same script without the profiler under ASAN for 30 s: exit 0, no reports.

## Observed (ASAN 3.12, CTimer; ITimer runs identical)
```
ERROR: AddressSanitizer: heap-use-after-free on address 0x72f01e0a8220 ... READ of size 8 thread T0
  #0 pyroscope_python_unwind::unwind_thread
  #1 pyroscope_python_unwind::handler
  #2 _native::signal_sampler::signal_handler
  #4 __asan::QuarantineCallback::Recycle ... #8 free      (interrupted inside the free() of the chunk)
0x72f01e0a8220 is located 32 bytes inside of 16384-byte region [0x72f01e0a8200,0x72f01e0ac200)
freed by thread T0 here:
  #0 free
  #1 _PyThreadState_PopFrame Python/pystate.c:3002:9
  #2 _PyEval_EvalFrameDefault Python/bytecodes.c:3323:13     (RETURN_GENERATOR)
previously allocated by thread T0 here:
  #1 allocate_chunk pystate.c:1297 / push_chunk pystate.c:2960 / _PyThreadState_PushFrame pystate.c:2987
  #4 _PyEvalFramePushAndInit ceval.c:1591
```
Release (20 s, 5 kHz CTimer): 3.12 [dropped: read_errors] 1.3% of samples; 3.11 1.0%; 3.13 0 (expected 0 everywhere; the
[dropped: truncated] ~51-56% in that profile is the known 256-frame limit, caused by the deliberately deep recursion).

## Root cause (verified from the ASAN report + CPython 3.12 source)
CPython 3.12 RETURN_GENERATOR (Python/bytecodes.c, 3.12 branch lines 3321-3323):
```
_PyInterpreterFrame *prev = frame->previous;
_PyThreadState_PopFrame(tstate, frame);          // frees the chunk if frame is its first frame
frame = cframe.current_frame = prev;             // only now is the freed frame unlinked
```
`_PyThreadState_PopFrame` releases the whole data-stack chunk (`_PyObject_VirtualFree`, an munmap in release builds and a
malloc/free in the ASAN build) while `tstate->cframe->current_frame` still points at the popped frame. A SIGPROF delivered in
that window (including on return from the munmap syscall or inside free()) makes python-unwind `walk()`
(rust/crates/python-unwind/src/lib.rs:219-251, first `read_usize(frame, PREVIOUS)`) read the freed chunk. Release: fault ->
kindasafe recovery -> Error::Read -> whole sample dropped as read_errors (lost CPU in generator-heavy code at the chunk edge).
ASAN: kindasafe's ASAN shim reports the poisoned load (kindasafe/kindasafe/src/asan.rs report_poisoned_load) -> abort.
3.11 has the same pop-then-unlink order in RETURN_GENERATOR (release loss reproduced). 3.13/3.14 are not affected, which matches
the experiments (verified in the 3.13 and 3.14 branch sources): `_PyThreadState_PopFrame` keeps the popped chunk as
`tstate->datastack_cached_chunk` and frees only the previously cached, unused chunk, so the frame being popped stays mapped.
## Coordinator verification (codex-1, 2026-12-03T04:42Z)
run.sh all with a fresh OUT dir:
- ASAN 3.12 CTimer and ITimer: heap-use-after-free READ in pyroscope_python_unwind::unwind_thread, 32 bytes inside a 16384-byte region
  freed by _PyThreadState_PopFrame pystate.c:3002 from _PyEval_EvalFrameDefault bytecodes.c:3323 (RETURN_GENERATOR). 2/2 runs.
- ASAN 3.12 baseline without profiler: exit 0, 0 reports.
- Release: 3.11 1.0% and 3.12 1.2% of samples [dropped: read_errors]; 3.13 0 (truncated share is the known 256-frame limit from the deep recursion).
