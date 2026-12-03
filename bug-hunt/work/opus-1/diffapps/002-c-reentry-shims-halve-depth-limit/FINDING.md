# 002: 3.12+: recursion through C (nested __repr__, @functools.lru_cache, ...) hits the 256-frame limit at ~130 Python frames, whole CPU becomes [dropped: truncated]

Severity: wrong-profile / missing-profile (weight kept, all stack information lost). Related to opus-1 finding 003
(256-frame limit), but a distinct trigger: here the Python stack is only ~130 frames, half the documented-in-code limit,
because hidden frames that are never emitted are counted. 003 noted only that "the entry shim frame also counts" (one frame);
this shows one hidden shim per C -> Python re-entry, so for code that recurses through C the effective limit is halved.
Affected: CPython 3.12, 3.13, 3.14, Signal CTimer and ITimer. Not affected: 3.10 and 3.11 (203-frame stacks pass, run-output-3.10.txt), PySpy (all depths).
Commit tested: main 6efc471, wheels ~/signal-bug-hunt/artifacts/wheels-6efc471/.

## Reproduce

    ~/signal-bug-hunt/work/opus-1/diffapps/002-c-reentry-shims-halve-depth-limit/repro.sh            # 3.11 3.12 3.13 3.14
    ~/signal-bug-hunt/work/opus-1/diffapps/002-c-reentry-shims-halve-depth-limit/repro.sh 3.12       # one version

repro.sh runs deeprepr.py through ~/signal-bug-hunt/artifacts/harness/run.sh (python:3.X-slim, --network none, capture
server) with Signal/CTimer, Signal/ITimer and PySpy at 100 Hz, upload_interval=10, then check.py counts per depth the ms of
CPU carrying exactly the complete expected stack `<module> ; phase ; Node.__repr__ x DEPTH ; burn` and lists every other
stack. deeprepr.py builds a linked list of DEPTH Node objects whose `__repr__` returns `'N(' + repr(self.child) + ')'`
(the usual nested-object repr pattern) and burns 1 s CPU at the leaf, for DEPTH in 60 120 124 125 126 127 128 140 200.

## Observed (run-output.txt)

3.12 Signal CTimer (3.13 and 3.14 identical, ITimer identical apart from the host's lower ITimer rate):

      depth  python_frames  ms_with_complete_expected_stack
         60             63       990
        120            123      1000
        126            129      1000
        127            130         0
        128            131         0
        140            143         0
        200            203         0
      other stacks:
          4000ms  [dropped: truncated]

3.11 Signal CTimer: 990-1000 ms complete stacks for every depth up to 200, no other stacks.
PySpy, 3.12/3.13/3.14: 700-1530 ms complete stacks for every depth (PySpy's weights are noisy on this loaded host), no drops.
Expected: full stacks for every depth (all are far below CPython's recursion limit and below the 256-frame cap that the
unwinder applies to the emitted stack). Reproduced 1/1 full matrix run (4 versions x 3 configs) plus the lru_cache matrix below and 1 earlier ad-hoc run
(depth 140: 95.2% / 96.5% truncated on 3.12 / 3.14 CTimer, 0% on 3.11).

Second, very common trigger, verified: memoized recursion with `@functools.lru_cache` / `@functools.cache` (the wrapper is
C, so every level re-enters the eval loop). lru.py + check_lru.py in this directory (run-output-lru.txt), CTimer 100 Hz:

      depth  python_frames   3.11 Signal  3.12 Signal  3.14 Signal  3.12 PySpy  3.14 PySpy   (ms with complete stack)
        100            103        990          990          990         990        1000
        126            129       1000         1000         1000        1070        1010
        127            130        990            0            0         870        1120
        150            153       1000            0            0        1130         970
      3.12 / 3.14 Signal: other stacks 2000 ms [dropped: truncated]

    run: H=~/signal-bug-hunt/artifacts/harness; PYRO_UPLOAD=10 $H/run.sh 3.12 ~/.cache/opus-1-diffapps/repro002lru/3.12-signal \
         ~/signal-bug-hunt/work/opus-1/diffapps/002-c-reentry-shims-halve-depth-limit/lru.py; \
         python3 .../check_lru.py ~/.cache/opus-1-diffapps/repro002lru/3.12-signal

Third trigger, verified: middleware-style chains of callable objects (`__call__` calling `self.next(x)`, the WSGI/ASGI
middleware and Django get_response pattern). callchain.py + check_callchain.py (run-output-callchain.txt): 3.12, 3.13,
3.14 Signal CTimer: depth 126 -> 1000 ms complete stacks, depth 127 and 150 -> 0 ms, 2000 ms [dropped: truncated];
3.11 Signal and 3.12 PySpy: complete stacks at every depth.

Other patterns with one C entry per level (not separately run): nested `__str__`/`__format__` via str()/f-strings,
`__eq__`/`__hash__` of nested keys, `functools.partial`-wrapped recursive callbacks, `getattr`/`__getattr__` delegation
chains, C-accelerated frameworks that call back into Python per nesting level.

## Root cause

rust/crates/python-unwind/src/lib.rs:211-246 `walk()`: `visited` is incremented for every frame in the chain before the
owner check, and `if visited == MAX_FRAMES { return Err(Error::Truncated) }` (MAX_FRAMES = 256, lib.rs:43 "including
skipped frames"). On 3.12-3.14 every C -> Python entry pushes an `entry_frame` with owner FRAME_OWNED_BY_CSTACK (3.14 also
FRAME_OWNED_BY_INTERPRETER), which `walk()` skips via SKIP_OWNERS (lib.rs:53-61, check at lib.rs:222-229) but still counts. With one C entry per
Python level, visited = 2 x depth + const: depth 126 gives 129 Python + 127 shim = 256 frames (passes), depth 127 gives
258 (dropped). 3.11 marks entry frames with a flag instead of separate frames, so it is not affected.
Possible fix: count only pushed (emitted) frames against the output cap and use a separate, larger bound for visited frames
(the loop bound only has to protect against cycles).
