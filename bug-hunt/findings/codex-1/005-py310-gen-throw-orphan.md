# 005 (frames sub-hunter 003): CPython 3.10: throw() into a yield-from/await chain produces caller-less stacks (same class as 001, different CPython site)

Severity: wrong-profile (low/medium). No crash, no ASAN report (ASAN 3.10 run clean, only the orphan stacks).
Affected: CPython 3.10, CTimer and ITimer. Not affected: 3.11 and 3.14 (0 orphan stacks on the same workload; 3.12 shows the
001 symptoms instead). Commit tested: main 6efc471. The coordinator may want to merge this into 001: same bug class (the
unwinder trusts a frame chain CPython is in the middle of relinking), but 001 lists 3.10 as clean and this is a separate
CPython code path with its own reproducer.

## Reproduce
`003-py310-gen-throw-orphan/run.sh` (release wheels artifacts/wheels-6efc471 in python:3.1X-slim, artifacts/harness capture server, 10 kHz).
w/yfthrow.py (single thread): outer() yield-from middle() yield-from inner(); in a loop g.throw(ValueError) x5 then g.close().
w/aiocancel.py: cancel 200 asyncio tasks awaiting handler -> mid -> leaf -> sleep, with cleanup work in finally blocks.
rootcheck.py: every sample of these single-threaded programs must start at <module>.

## Observed (release, 15 s, 10 kHz). Expected: 100% rooted at <module>.
- 3.10 CTimer yfthrow: 0.73% of samples orphan: `outer (yfthrow.py:20)` alone 0.40%, `middle (yfthrow.py:18)` alone 0.33%.
- 3.10 ITimer yfthrow: 0.73% orphan (same two stacks). Verification re-run via run.sh: CTimer 0.55%, ITimer 0.56% (2/2 runs each timer). ASAN 3.10 CTimer yfthrow, 30 s: 0.18% orphan, no ASAN report.
- 3.11 yfthrow: 0 orphan (0.06% read_errors, the 001 window). 3.14 ASAN yfthrow (ITimer, and CTimer at 10 kHz): 0 orphan.
- 3.10 asyncio cancellation (aiocancel.py): 0.02% and 0.05% orphan in 2 runs (lone `mid (18)`, `leaf (13)`, `handler (22)`), small because the window is short.
- Python's own `traceback.extract_stack()` inside inner() during the throw shows the full `<module> ; run ; outer ; middle ; inner`
  on 3.10, 3.11 and 3.14 (w/tbcheck.py), so this is a transient state, not CPython's steady-state view.

## Root cause (CPython 3.10 source, Objects/genobject.c `_gen_throw`, 3.10 branch lines 449-461)
```
assert(gf->f_back == NULL);
Py_XINCREF(f);
gf->f_back = f;
tstate->frame = gf;            // publish the delegating generator frame
...
ret = _gen_throw((PyGenObject *)yf, ...);
gf->f_state = state;
Py_CLEAR(gf->f_back);          // gf->f_back = NULL (plus the decref of the caller frame)
tstate->frame = f;             // only now is the caller restored
```
Between `Py_CLEAR(gf->f_back)` and `tstate->frame = f` (and possibly before `gf->f_back = f` if the compiler sinks that store),
`tstate->frame` is the suspended generator frame whose f_back is NULL. A SIGPROF there makes python-unwind `walk()`
(rust/crates/python-unwind/src/lib.rs:219-251; 3.10 PREVIOUS = f_back) publish a stack that starts at outer/middle with all callers
missing. The lone outer/middle frames at their `yield from` lines match this exactly. Hypothesis: the larger share in the tight loop
comes from the Py_DECREF inside Py_CLEAR widening the window.

Reproducer dir in this findings folder: 005-py310-gen-throw-orphan/. Dedup note: same bug class as codex-1 001 (unwinder trusts a half-relinked frame chain), different CPython site and version (3.10).

## Coordinator verification (codex-1, 2026-12-03T05:20Z)
run.sh with a fresh OUT dir (the last aiocancel step was cut by my timeout; first four specs completed):
3.10 CTimer yfthrow 0.46% orphan stacks (outer(yfthrow.py:20) alone 0.26%, middle(yfthrow.py:18) alone 0.21%); 3.10 ITimer 0.53% (same two stacks);
3.11 CTimer 0 orphans (0.01% read_errors); 3.14 CTimer 100% rooted at <module>.
