# codex-1-frames notes (sub-hunter; topic: frame churn while SIGPROF lands)

## FINAL SUMMARY (05:22Z, final; no runs after 05:20Z)
Three confirmed findings, each with a self-contained run.sh re-run end to end (filed by codex-1 as 001, 002, 005):
- 001-stale-cframe-frames (filed 001): 3.11/3.12 unwinder follows half-linked frames. (A) The eval-loop prologue publishes
  tstate->cframe before cframe.current_frame is written (3.11 and 3.12). (B) 3.12 only: GCC sinks new_frame->previous below
  cframe.current_frame at inlined-call and generator-resume sites. ASAN 3.12 stack-use-after-return in unwind_thread
  (5/5 full + 2/2 minimal runs, both timers). Release 3.12 impossible stacks: 0.2-2% in generator code, ~0.3% orphan coroutine
  stacks in asyncio. 3.11 is rare. 3.10/3.13/3.14 clean.
- 002-return-generator-freed-chunk (filed 002): RETURN_GENERATOR frees the data-stack chunk before unlinking the frame.
  ASAN 3.12 heap-use-after-free in unwind_thread (3/3 runs, both timers). Release 3.11/3.12 drop ~1% of samples as read_errors.
  3.13/3.14 not affected: they cache the popped chunk (datastack_cached_chunk) instead of freeing it. The filed copy predates
  this correction; the current text is in this directory.
- 003-py310-gen-throw-orphan (filed 005): CPython 3.10 _gen_throw clears gf->f_back before restoring tstate->frame.
  throw()/close() into yield-from/await chains gives caller-less stacks: 0.46-0.73% in a tight loop, 0.02-0.05% for asyncio
  cancellation, both timers. 3.11/3.14 clean. Same class as 001.
Round 2 (ASAN 3.10/3.14, both timers, up to 10 kHz) found no ASAN report, panic or crash. It covered RecursionError at the limit,
exception groups, async generators, asyncio with many tasks, gc/__del__/weakref callbacks, ctypes callbacks and the
yield-from throw test. Static checks: 3.13/3.14 publish the current frame only after writing every field the unwinder reads;
3.10 frame links are separated from the publish by a function call.
No release-build crash, hang or panic found in this topic: every stale read was either in mapped memory or recovered by kindasafe.
Dup seen: F1 resolver UAF also fires at plain interpreter exit (<module> code freed by run_mod) on 3.14 ASAN.
No unverified candidates outstanding.

## Method
w/churn.py: frame-churn workload with a strict call grammar (sorted/map/reduce key callbacks, generators incl. yield from,
send/throw/close, exceptions through 60 frames + finally, RecursionError at limit 200, __del__, __hash__/__eq__ in dict ops,
C re-entry recursion via map, ctypes qsort callback, gc.collect of cycles with generators + weakref callbacks + gc.callbacks,
sys._getframe/f_locals/tracebacks kept alive, except* on 3.11+), main thread + 2 threading threads.
validate.py: checks every sampled stack's parent->child edges against the grammar (complete root-to-leaf check, weighted).

## Timeline
- 04:22Z start. Read python-unwind/src/lib.rs (walk: tstate->cframe->current_frame on 3.11/3.12, owner skip on 3.12+).
- 04:24Z 3.12 trial at 1000 Hz: lone [gen_t] stacks -> lead.
- 04:25Z 10 kHz CTimer 3.11/3.12/3.13: 3.12 BAD 0.03% (lone gen_t, gen_outer, gen_t;gen_t), 3.11 only read_errors, 3.13 clean.
- Disassembly 3.12.16: _PyEval_EvalFrameDefault publishes tstate->cframe=&cframe (0x1f45f3) ~20 insns before writing
  cframe.current_frame (0x1f464e); 3.11.18: 0x1bba84 vs 0x1bba94. Walker reads an uninitialised C-stack slot in that window.
- narrowed: 3.12 phase_genthrow CTimer 0.32% BAD + 0.33% read/invalid drops; phase_gen ITimer 1.97% BAD.
- 3.11 narrowed 20 s: 0.01% BAD (lone gen_t(59)) + 0.04% read_errors.
- ASAN 3.12 full workload 5 kHz: stack-use-after-return READ in pyroscope_python_unwind::unwind_thread, address = offset 8
  (previous) of 'entry_frame' of a returned _PyEval_EvalFrameDefault; interrupted at ceval.c:698 (prologue). => 001.

- 04:33Z ASAN 3.14 minimal control (c_rec, 60 s): no unwinder report; at exit the resolver hit heap-use-after-free on the
  <module> code object freed by run_mod (known F1, dup: shows F1 also fires on a plain script exit, without exec).
- 04:35Z angle: RETURN_GENERATOR pops (frees) the data-stack chunk before current_frame moves to the caller (3.11-3.14 source).
  w2/chunkgen.py (generator function called at every depth 0..699 so its frame lands at a chunk base). ASAN 3.12 CTimer:
  heap-use-after-free READ in unwind_thread after 5 s, chunk freed by _PyThreadState_PopFrame <- bytecodes.c:3323 => 002.
- 3.10 release churn 20 s 10 kHz: 0 BAD.
- 002 confirmed: ASAN 3.12 3/3 (ctimer+itimer, 5-7 s), baseline 30 s clean; release read_errors 3.12 1.3%, 3.11 1.0%, 3.13 0.
  ASAN 3.14 chunkgen 100 s: clean. (3.13 no ASAN image.)
- 04:39Z asm scan of 3.12.16 eval loop: 3 DISPATCH_INLINED sites store cframe.current_frame before new_frame->previous
  (window B, explains lone generator frames at yield lines). Same scan: none in 3.11/3.13/3.14. Added to 001.
- asyncio (w3/aio.py, gather 200 tasks): 3.12 0.23-0.29% orphan stacks + ~0.3% drops (both timers); 3.13 100% ok. Added to 001.
- Controls clean: 3.14 release churn 0 BAD; ASAN 3.14 churn 25 s no report; ASAN 3.10 churn 25 s no report, 0 BAD;
  ASAN 3.12 asyncio 25 s no report (window A under ASAN needs nested C re-entry like map/reduce callbacks).

## Findings
- 001-stale-cframe-frames.md
- 002-return-generator-freed-chunk.md

## Dead ends / no bug
- 3.13 (tstate->current_frame, no cframe): 0 BAD in 20-35 s at 10 kHz.

- walk(): `SKIP_OWNERS & (1 << owner)` with a garbage owner byte >= 8 from a stale frame would panic with overflow checks,
  but release and ASAN wheels build with the release profile (setuptools-rust default, no overflow-checks) -> masked, no panic. Not reported.
- 3.12 yield-from throw/close (w4/yfthrow.py): 0.27% orphan stacks + 0.27% drops; 3.11 only 0.06% read_errors. Folded into 001.
- 3.11 release garbage: 2 of 4 runs (23 and 38 samples), read_errors in all runs.

- 04:45Z (coordinator: 001 filed, move on). Round 2, ASAN 3.10/3.14 at 5 kHz, both timers:
  * asyncio gather 200 tasks + async generators (w3/aio.py) 30 s: no report, no panic, 100% stacks rooted at <module> (3.14 2234 rounds, 3.10 1334).
  * w5/deep.py (RecursionError at limit 6000 on 3.14 / 1200 on 3.10, generators+async generators+coroutines created/thrown/closed at
    every depth, ExceptionGroup split, raising __del__ + weakref callbacks in cycles, raising ctypes callbacks, gc.collect mid-recursion)
    40 s: no report, ~1.5M recursions, ~30k ignored exceptions; stacks >256 truncated (known).
- Static: 3.13/3.14 publish tstate->current_frame only after the frame fields the unwinder reads (executable, previous, owner);
  the only late stores in 3.13 are to stackpointer (0x40), never read. 3.10: every f_back link is separated from tstate->frame = f by a call.
- 002 scope: 3.13/3.14 cache the popped chunk (datastack_cached_chunk) instead of freeing it -> not affected (source checked).

- 04:50Z ASAN sweep 3.10/3.14, both timers: churn 10 kHz 50 s (0 BAD, 48 G samples each), churn ITimer 40 s, yfthrow, chunkgen ITimer:
  no ASAN report or panic anywhere. 3.14 churn ITimer: 2 "BAD" samples = ctypes CDLL.__getattr__ under phase_qsort (grammar gap, legit).
- ASAN 3.10 yfthrow: 0.18% orphan stacks (lone outer/middle) -> CPython 3.10 _gen_throw clears gf->f_back before restoring
  tstate->frame. Release 3.10: 0.73% both timers; 3.11/3.14 0. asyncio cancellation on 3.10: 0.02%. => 003.
- SIGPROF handler: SA_SIGINFO|SA_RESTART, no SA_NODEFER (no self-nesting), no SA_ONSTACK (small stacks covered by opus-2).

## Unconfirmed leads
- 3.11 window A (3 instructions) gives rare garbage (1 of 3 runs); no 3.11 ASAN image to confirm an ASAN report.
