# opus-1-diffapps STATUS (updated 04:50Z)
Harness: ~/signal-bug-hunt/work/opus-1/diffapps/wl/{wl.py,run.sh,cmp.py}; outputs ~/.cache/opus-1-diffapps/out/MODE-PYVER-CFG[SUF].
run.sh MODE PYVER [ctimer itimer pyspy] (env SUF, PYRO_RATE, WL_DUR); cmp.py DIR... prints per-complete-stack share side by side.
Third-party wheels (jinja2, pydantic 2.14/pydantic-core 2.50, attrs, uvloop) for 3.10-3.14 in ~/.cache/opus-1-diffapps/pkgs.

## Findings
- 001-py311-c-callback-entry-read-errors (low): 3.11 and 3.12, 0.05-0.5% of samples dropped ([dropped: read_errors] /
  [dropped: invalid_code_type]) in dense C->Python callback loops (3.11 map(tiny), 3.12 re.sub repl / dict/sorted/pickle
  callbacks); 3.11 map 15/15 runs, 3.12 re 6/6 runs; 0 on 3.10/3.13/3.14 and on a Python->Python control. Hypothesis:
  3.11/3.12 _PyEval_EvalFrameDefault publishes tstate->cframe before cframe.current_frame is initialized.
- 002-c-reentry-shims-halve-depth-limit (wrong/missing profile): 3.12-3.14, recursion through C (nested __repr__ via repr())
  is 100% [dropped: truncated] from 130 Python frames on (129 pass), because each C->Python entry's hidden CSTACK shim frame
  counts toward MAX_FRAMES=256. 3.10/3.11 and PySpy fine at depth 200. Variant of known 003, distinct trigger (effective limit
  halved). Verified realistic triggers: @functools.lru_cache recursion, middleware-style __call__ chains (3.12/3.13/3.14).

## Impact data for known findings (not re-reported)
- known 010 (freed code objects -> resolve_error), realistic manifestation: import-time CPU. Workload wl.py imports
  (pydantic, jinja2, attrs, asyncio, email, http.server, decimal, xml.dom, logging.handlers, unittest, argparse, pydoc):
  25-30% of all import-time samples are [dropped: resolve_error] on 3.12 and 3.14, CTimer and ITimer, 8/8 runs
  (module body code objects are freed right after exec, resolver drains every 10 ms, signal_backend.rs:52). PySpy keeps them.
  Steady-state apps show 1-2% resolve_error coming from startup imports. Repro: cd wl; SUF=-r1 PYRO_RATE=1000 ./run.sh imports 3.12
- known 002 short threads: ThreadingHTTPServer handler threads (1 per request, ~1 ms CPU) completely missing under CTimer.
- known 012 ITimer skid: http do_GET CPU attributed to the send() line after it; ThreadPool idle _worker queue.get line gets ~2%.

## Explored, Signal clean (complete root-to-leaf stacks and lines match workload structure, CTimer vs ITimer shares agree)
- jinja2 compiled template + Python filter, pydantic v2 field_validator via pydantic-core, dataclasses (<string>) + attrs generated
  __init__, json object_hook/default, re.sub repl callback, functools cached_property/lru_cache: 3.10, 3.11, 3.12, 3.13, 3.14
- uvloop.run gather of coroutines: 3.12, 3.14
- builtins calling back into Python (dict __hash__, sorted __lt__, pickle __reduce__, sum(genexpr)): 3.12, 3.14
- GIL-released native CPU (zlib.compress, hashlib.sha256 in 4 threads) 3.12/3.14: Signal exact
- ThreadPoolExecutor(4) "web app" (pydantic + jinja + json per request): 3.12, 3.14 consistent
- multi-upload (upload_interval=1, 11 windows) vs single upload: identical shares
- stdlib asyncio await chain + async generator (3.11/3.12/3.14): clean; configure() called from a non-main thread (3.12/3.14): clean
- 3.13 one sample go(wl.py:0) under ITimer: implicit return after for-loop has no line in 3.13 (CPython f_lineno is None there too), not a bug
- co_filename with lone surrogates (os.fsdecode of a Latin-1 path, /srv/caf\udce9/app.py), 3.10/3.12/3.14: Signal emits the
  frame with U+FFFD replacement, complete stacks (wl2/surr.py)
## PySpy-side artifacts seen (not Signal bugs, not reported)
- PySpy drops the whole frame whose co_filename contains a lone surrogate (stack ends at the caller), 3.10/3.12/3.14 (wl2/surr.py)
- PySpy leaf line one past hot loop (return line) 5-13%; mixed caller frames (lru f calling C.prop, attrs __init__ calling
  D.__post_init__, missing BaseModel.__init__); PySpy total weight 2.5-3.5x actual CPU when the host is loaded (12 containers).

## Final summary (04:50Z)
Two findings written (001 low: 3.11/3.12 C->Python entry-window drops; 002: 3.12-3.14 hidden C-stack shim frames count toward
the 256-frame cap, so recursion through C (lru_cache, __call__ chains, nested __repr__) loses all stacks from ~130 Python
frames on). Brief workloads (jinja2, pydantic v2, dataclasses/attrs, json hooks, re.sub, uvloop, functools caches, http.server,
asyncio, ThreadPool web app, GIL-released native threads) are otherwise Signal-clean on 3.10-3.14; differences vs PySpy were
PySpy artifacts or known findings (002, 005, 010, 012). Scripts: wl/ (harness), wl2/, 001-*/repro.sh, 002-*/repro.sh.
