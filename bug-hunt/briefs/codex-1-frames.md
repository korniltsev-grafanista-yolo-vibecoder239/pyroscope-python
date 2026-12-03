# codex-1-frames: frame churn while SIGPROF lands (crash / ASAN hunt)

Read /home/user/signal-bug-hunt/briefs/codex-1-common.md first. Work dir: /home/user/signal-bug-hunt/work/codex-1/frames/

Goal: crash, ASAN-report or garbage-frame the async-signal unwinder (rust/crates/python-unwind, kindasafe, rust/src/signal_sampler.rs)
by having frames created and torn down at very high rates while sampling at 1000-10000 Hz, both timers, 3.10-3.14
(ASAN images 3.10/3.12/3.14 first, release wheels for 3.11/3.13).
Angles:
- generators, coroutines, async generators: create/close/throw/send in tight loops, generator finalisation via gc, yield from chains, asyncio.gather of many tasks.
- exceptions unwinding through many frames, RecursionError at the recursion limit (and sys.setrecursionlimit huge with deep recursion beyond the unwinder max depth),
  try/finally cleanup, contextlib, exception groups (3.11+).
- C callbacks re-entering the eval loop: sorted(key=...), map/filter, functools.reduce, __eq__/__hash__ in dict ops, ctypes CFUNCTYPE callbacks (qsort), __del__ and weakref callbacks,
  gc.callbacks, gc.collect mid-loop with cyclic garbage containing frames.
- 3.11+ specifics: frames owned by generators vs thread, frame objects materialised (sys._getframe, tracebacks kept alive, f_locals) then the frame freed; 3.12+ inlined comprehensions;
  3.13/3.14 code paths in python-unwind (read the per-version code in rust/crates/python-unwind and python-offsets and target the frame kinds / owner tags it handles).
- Read the unwinder code first and look for assumptions (e.g. frame owner, previous pointer, code object type checks, stack chunk boundaries) you can break from pure Python.
Not in scope (already found): freed code objects via exec/compile in a loop (resolver UAF), 256-frame truncation.
