# opus-1-resolve STATUS (updated 2026-12-03T04:22Z, FINAL) - deadline 05:30Z (stop new angles 05:10Z)

Infra: wheels built by opus-2-load (artifacts/*.whl), hardlinked to artifacts/wheels-6efc471/. Capture harness
published at artifacts/harness/ (server.py, decode.py, pb.py, pyroenv.py, run.sh, README.md).
NOTE: run.sh before ~03:41Z ignored PYRO_* env vars (sudo strips env) - fixed.

Ground-truth workload: work/opus-1/resolve/gt/ (gt.py ~48 scenarios, check.py, matrix.sh). Each scenario
records CPython's own stack (sys._getframe, f_lineno, co_qualname/co_name, co_firstlineno) and burns CPU on
one known line; check.py compares complete root-to-leaf stacks + weights for last/first/none modes.

## Findings (work/opus-1/resolve/NNN-*/FINDING.md + run.sh)
- 002-str-subclass-drops-stack: str-subclass co_filename/co_name -> whole stack [dropped: resolve_error] (all
  versions, both timers); PySpy keeps callers. Low.
- 003-freed-code-drops-samples: code objects freed < ~10 ms after running (exec'd snippets, short module bodies)
  -> 17-57% of total weight dropped as resolve_error (3.10-3.13, both timers); kept refs / PySpy: 0%. Low/medium,
  consequence of deferred resolution (documented stale-read rejection).
- 004-subinterp-empty-and-split-stacks: 3.14 subinterpreters: ~24% resolve_error on create/close (Signal only,
  003 mechanism), ~11% empty-stack samples and missing main-interpreter caller frames (PySpy same). Low.
- 001-init-shim-frame: 3.13/3.14 extra `__init__ (__init__:0)` frame under specialized class instantiation
  (CPython _Py_InitCleanup shim; CPython hides it as incomplete frame). Both timers. PySpy same.

## Results so far (3.10, 3.11 all modes/timers; 3.12-3.14 running)
Everything exact (stacks, names, files, lines in all 3 modes) for: plain, multi-line call, chained call,
closures, decorators (wraps), lambda, class body, module level via import, exec/eval/<string>, custom
filenames, latin-1/UCS-2/UCS-4/emoji names and filenames, empty names, 4096-char names, 4000-char filenames,
genexpr, listcomp (3.12 inlined), generators, yield from, coroutines/asyncio, async generators,
line gaps >127 and 70000, firstlineno 100000, >64KiB bytecode offsets, EXTENDED_ARG, recursion, sorted key,
metaclass __call__, property, __getitem__/__add__/__getattribute__ dunders, except/finally blocks, with __enter__,
functools.partial; with call sites warmed up (specialized) too.
Minor/known (not filed as bugs):
- names > 4096 chars: whole stack -> [dropped: resolve_error] (documented limit; PySpy also fails, drops frame).
- str-subclass co_filename (compile(src, StrSub(...))) or co_name: resolver exact type check -> whole stack
  [dropped: resolve_error]; PySpy also cannot read the frame but keeps the rest of the stack.
- empty co_linetable: signal line 0, CPython None, PySpy firstlineno.
- freed/reused code objects (exec fresh code, ~2 ms each, 8 s on 3.12): no misattribution, no garbage observed.
- Stale docstring rust/src/lib.rs:337 (Signal "3.11 to 3.14 only, no ... line numbers") - doc nit.
For opus-1-weights: ITimer loses ~40% weight vs thread CPU in single-thread busy loops (3.10/3.11/3.12/3.13/3.14,
e.g. 1.8 s observed for 3.0 s CPU), no [dropped] reason; CTimer exact. Also ITimer charges resolver-thread CPU
(long-name decoding) to app stacks (expected for ITIMER_PROF).

## Coordinator angles (04:00Z)
- (1) 3.14 subinterpreters: names/files/lines correct and never mixed between interpreters (per-interpreter
  view = CPython traceback view); issues filed as 004.
- (2) CPU-heavy Python signal handler (SIGALRM): stacks `<module> ; interrupted (loop line) ; handler (hot line)`
  exact on 3.10/3.12/3.14, both timers, same as PySpy. Dead end.
- (3) __qualname__/__name__ reassignment, functools.update_wrapper, code.replace(co_name/co_qualname/co_filename)
  swapped into a warmed-up call site: profile uses code-object names, matches PySpy and CPython traceback. Dead end.
- (4) str subclass: filed as 002.
## Other dead ends
- sys.monitoring (LINE/INSTRUCTION/PY_START/JUMP with C callback) and sys.setprofile: lines exact 3.10-3.14.
  3.14+monitoring genexpr: ~20-28% outside generator frame in both Signal and PySpy (real CPython time).
- Non-main threads (whole gt suite in threading.Thread): exact on 3.10/3.12/3.14.
- 30 upload windows (crossing STRING_TABLE_RESET_WINDOWS=20): names consistent.
- Non-compact (legacy, exact-type) str as co_filename/co_name on 3.10/3.11 (ctypes PyUnicode_FromUnicode):
  decoded correctly (UCS-4 / latin-1), same as PySpy.
- 003 runs checked for garbage/unrelated names in surviving samples: none (freed code is dropped, not garbled).

## Coordinator angles round 2 (04:07-04:14Z) - all dead ends, no new findings
Workload angles23/b23.py, checker angles23/check_b23.py (8 expected complete stacks + weights), results
angles23/b23-results.txt: 3.10-3.14 x {Signal CTimer, Signal ITimer, PySpy} x {LastInstruction, First} = 30 runs.
- (a) SIGUSR1 sent from another thread (threading.Timer + os.kill) with a 1 s CPU handler on the main thread, and
  SIGALRM handler (ITIMER_REAL) that is itself interrupted by a SIGUSR1 handler: stacks
  `<module> ; nested (30) ; alrm (20) ; usr1 (14)` etc. exact, 99.6-100% of weight on the expected stacks in every
  run, CTimer weights exact (1.00 normalized), same as PySpy. ITimer: weight-only phase noise (known host issue).
- (b) code.replace(co_firstlineno=5000, co_name, co_qualname, co_filename) swapped into a warmed-up call site:
  `fl.qual (/swapped/fl.py:5003)` (3.10: fl_name), First mode 5000; __code__ swapped while the frame runs: running
  frame stays `swapper`, next call `replacement`; __qualname__/__name__ reassignment and update_wrapper do not
  change profile names (code-object names, as CPython tracebacks and PySpy). Exact on all versions/timers.
- (c) LineNo.First = co_firstlineno everywhere, identical for Signal (both timers) and PySpy on 3.10-3.14:
  decorated function -> first decorator line (`@deco`, gt.py:65), generator/coroutine/async generator -> def line,
  class body -> class line, lambda -> lambda line. Also gt suite with PySpy First on all versions: same lines.

## Coordinator angles round 3 (04:15-04:22Z) - all dead ends, no new findings
- (c) LineNo.First: see round 2 (co_firstlineno everywhere, decorator line for decorated functions, Signal = PySpy).
- (d) prologue / return / yield: prologue/d.py + prologue/run.sh + prologue/check.py. A sys.setprofile callback
  burns 0.4 s CPU while the target frame sits at its first instruction or prologue (call event: RESUME,
  COPY_FREE_VARS/MAKE_CELL for cells/closures, generator and coroutine first entry, generator resume; 3.10
  f_lasti = -1) or at return / yield (return event). Ground truth = CPython frame.f_lineno of every frame.
  3.10-3.14 x {CTimer, ITimer} x {last, first, none}: 99.7-100% of weight on the exact expected stacks in every
  run, 0 bad scenarios with CTimer (ITimer only weight noise). PySpy is wrong on 3.10 call events (line + 1,
  81% matched); Signal is right.
- (e) synthetic line tables: synthetic-linetable/e.py + run.sh. code.replace(co_linetable=handmade,
  co_firstlineno=...) using every 3.11+ entry form (short 0-9, one-line 10-12, no-column 13, long 14, no
  location 15) and 3.10 pairs incl. zero-length big-delta ranges and -128: hot line below co_firstlineno
  (963 with firstlineno 1000), line 2,000,000,000 (3.11+) / 100000 (3.10), no-location body. Signal matches
  CPython co_lines() exactly on 3.10-3.14 (no-location -> 0, clamp of -1), First = co_firstlineno, None = 0.
  PySpy is wrong for the no-location body (100011 / 138). Malformed tables (e_malformed.py: garbage bytes,
  truncated entry, table ending early, > 1 MiB table) on 3.10/3.12/3.14: no crash, stack kept, line 0
  (> 1 MiB is the deliberate MAX_LINE_TABLE_BYTES bound, lines.rs:9).

## Final summary (04:22Z)
Matrix: gt.py (48 scenarios) x CPython 3.10-3.14 x {CTimer, ITimer} x {LastInstruction, First, NoLine} + PySpy,
complete root-to-leaf stack + weight comparison against CPython's own frame view. Resolution of names
(co_qualname on 3.11+, co_name on 3.10, same as PySpy), filenames and line numbers is exact in every mode for
every scenario except the filed findings and the documented 4096-char name limit. ITimer runs differ only in
total weight (host tick accounting, covered by opus-1-weights 003 / opus-2 001). PySpy is worse than Signal on
some scenarios (>64 KiB bytecode on 3.11+, names of 4096 chars, subinterpreters in one run).
Findings (all with run.sh + FINDING.md):
  001-init-shim-frame (3.13/3.14 extra `__init__ (__init__:0)` frame; PySpy same)  - verified by coordinator
  002-str-subclass-drops-stack (low)
  003-freed-code-drops-samples (low/medium, consequence of deferred resolution)
  004-subinterp-empty-and-split-stacks (low; resolve_error part is Signal-only, rest parity with PySpy)
Not filed: names > 4096 chars drop stack (documented); empty co_linetable -> line 0 (signal_backend.rs:169
clamps -1 to 0); stale docstring rust/src/lib.rs:337.
Reusable artifacts: artifacts/harness/ (run.sh one-liner docker runner, capture server, decoder),
work/opus-1/resolve/gt/ (ground-truth workload + checker + matrix.sh).
