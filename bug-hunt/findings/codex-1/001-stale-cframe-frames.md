# 001: 3.11/3.12 unwinder follows half-linked frames (cframe.current_frame published before it / frame->previous is written): ASAN stack-use-after-return + garbage stacks

Severity: ASAN (breaks asan.md "no reports" rule; aborts the process under ASAN) + wrong-profile (impossible stacks in release builds).
Not a release-build crash: the stale reads land in mapped memory or are recovered by kindasafe.
Affected: CPython 3.12 (both timers; ASAN 4/4 full-workload runs and 2/2 minimal runs; release garbage stacks in every run),
CPython 3.11 (same window, 3 instructions wide: garbage stacks seen in 1 of 3 release runs, read_errors drops in all).
Not affected: 3.13 and 3.14 (they write frame->previous and the entry frame before publishing tstate->current_frame; 0 bad stacks).
3.10: see notes.md (control run). Commit tested: main 6efc471.

## Reproduce
One command (all modes): `001-stale-cframe-frames/run.sh` (release: grammar-validated capture via artifacts/harness; asan: full workload).
Minimal ASAN-only: `001-stale-cframe-frames/minimal.sh ctimer` (or `itimer`); baseline `NOPROF=1 DUR=30 minimal.sh` -> clean.
- Images: python:3.11.18-slim, python:3.12.16-slim, python:3.13.18-slim (release wheels artifacts/wheels-6efc471),
  pyroscope-python-asan:3.12 with artifacts/asan-3.12 wheel (--ulimit nofile=65536).
- w/minimal.py: single thread, `c_rec(40)` = Python -> list(map(c_rec, [n-1])) -> Python ... (nested C->eval re-entry), 5 kHz.
- w/churn.py + validate.py: workload with a strict call grammar (generators send/throw/close, yield from, sorted/map/reduce
  key callbacks, ...). validate.py checks every root-to-leaf stack's parent->child edges against the grammar, weighted.

## Observed
ASAN 3.12 minimal (ctimer abort after 13 s, itimer after 15 s; baseline without profiler: 30 s clean, 118555 loops):
```
ERROR: AddressSanitizer: stack-use-after-return on address 0x7744c81e1178 ... READ of size 8 thread T0
  #0 pyroscope_python_unwind::unwind_thread
  #1 pyroscope_python_unwind::handler
  #2 _native::signal_sampler::signal_handler
  #3 libc (signal trampoline)
  #4 _PyEval_EvalFrameDefault Python/ceval.c:698:42      (interrupted in the prologue; other runs: ceval.c:698 / 701)
  #5 _PyObject_VectorcallTstate / map_next / functools_reduce ...
Address ... is located in stack of thread T0 at offset 376 in frame _PyEval_EvalFrameDefault ceval.c:657
    [336, 352) 'cframe'
    [368, 448) 'entry_frame' <== Memory access at offset 376 is inside this variable   (offset 8 = previous)
```
Release 3.12, 10 kHz, impossible stacks (expected: 0; every stack must start at <module>/worker and follow the grammar):
- CTimer, phase_genthrow only, 15 s: 0.23% of weight BAD + 0.30% read_errors/invalid_code_type drops. Examples:
  `gen_t (churn.py:54)` alone (suspended generator frame with no callers), `gen_t (59) ; gen_t (50)` (gen_t never calls
  gen_t; line 50 is the def line), `<module>;main;phase_genthrow;leaf` (gen_t frame missing).
- ITimer, phase_gen only, 15 s: 2.17% BAD: lone `gen_outer (43)`, lone `gen_inner (40)`, `gen_inner (38) ; gen_outer (42)` without callers,
  `...phase_gen;gen_outer;leaf` (gen_inner missing).
Release 3.11 (20 s, 10 kHz CTimer, 4 phases): run A: 0.01% BAD (lone `gen_t (59)`) + 0.04% read_errors; run B: 0 BAD.
Release 3.13 same workload: 0 BAD in 2 runs.

## Root cause (verified by disassembly + ASAN report; exact stale contents are hypothesis)
python-unwind `current_frame()` (rust/crates/python-unwind/src/lib.rs:212-217) on 3.11/3.12 reads
`tstate->cframe->current_frame`. CPython's `_PyEval_EvalFrameDefault` prologue publishes `tstate->cframe = &cframe` before
it initialises the C-stack local `cframe.current_frame`:
- 3.12.16 libpython: `mov %rax,0x38(%rdi)` (tstate->cframe = &cframe) at 0x1f45f3, `movaps %xmm0,-0x100(%rbp)`
  (cframe.current_frame = frame, cframe.previous = prev) at 0x1f464e, about 20 instructions later.
- 3.11.18 libpython: 0x1bba84 (publish) vs 0x1bba94 (movups current_frame/previous), 3 instructions.
A SIGPROF landing in that window makes `walk()` (lib.rs:219-251) follow whatever stale pointer is in the uninitialised stack slot:
a dead entry_frame of a returned eval-loop invocation (the ASAN report: the `previous` read at entry_frame+8), an old generator
frame, or a dead data-stack frame. In release builds the type check passes for those stale frames because their code objects are
still alive, so the stack is published with wrong frames (or dropped as read_errors/invalid_code_type). Every C->Python re-entry
(generator send/throw/close/next from C, map/sorted/reduce callbacks, __del__ ...) opens the window, so generator- and
callback-heavy code gets the most garbage. In 3.13/3.14 the prologue writes entry_frame and frame->previous before
`tstate->current_frame = frame` (3.13.18: 0x1990d6 before 0x1990e4; 3.14.10: 0x1aee8c/0x1aee97 before 0x1aee9e), so those versions are clean.
Window B (3.12 only; explains most release garbage stacks): at three DISPATCH_INLINED sites in 3.12.16
`_PyEval_EvalFrameDefault` (inlined Python calls and SEND_GEN/FOR_ITER_GEN generator resumption) GCC sinks the
`NEW_FRAME->previous = frame` store below `cframe.current_frame = NEW_FRAME` (C source order is the reverse; plain stores, no
compiler barrier): 0x1f7391 -> 0x1f73b2, 0x1f985e -> 0x1f9876 (return_offset = oparg, i.e. SEND_GEN/FOR_ITER_GEN), 0x1fc085 -> 0x1fc0a3.
In that 4-7 instruction gap the new frame is current while its `previous` is still the old value: NULL for a resumed generator
(YIELD_VALUE sets gen_frame->previous = NULL), which gives exactly the observed lone `gen_t (54)` / `gen_outer (43)` /
`gen_inner (40)` stacks at yield lines, and a stale data-stack word for a pushed function frame, which gives the
missing-middle-frame stacks (`phase_gen;gen_outer;leaf`). The same scan finds no such reordering in 3.11.18, 3.13.18 or 3.14.10.
The python-unwind docs already say ownership is "a runtime assumption, not a proof for every CPython interruption point".
This is a concrete interruption point where it fails on 3.11/3.12.
## Coordinator verification (codex-1, 2026-12-03T04:35Z)
- ASAN 3.12 minimal.sh ctimer: stack-use-after-return in pyroscope_python_unwind::unwind_thread, interrupted at ceval.c:698, access inside
  'entry_frame' (offset 376, the previous field) of a returned _PyEval_EvalFrameDefault; process exit code 1. Baseline NOPROF=1 DUR=30: 154376 loops, exit 0.
- run.sh release (fresh OUT dir): 3.12 CTimer phase_genthrow BAD 0.17% of weight; 3.12 ITimer phase_gen BAD 2.17% (lone gen_outer(churn.py:43) /
  gen_inner(churn.py:40) stacks on a threading.Thread worker that must always have Thread._bootstrap..phase_gen as callers); 3.11 CTimer 0.014%; 3.13 CTimer 0 (control).
- Reproduced 1/1 ASAN, 1/1 release run per config.
