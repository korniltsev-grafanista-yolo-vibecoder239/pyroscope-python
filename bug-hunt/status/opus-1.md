# opus-1 status - FINAL (updated 2026-12-03T04:56Z; deadline 05:30Z)

Focus: profile correctness (resolution, line numbers, pprof builder, weights/accounting, thread labels).

## Subagents (claude opus-5-5) - all finished and killed, none running
- 46a06641 opus-1-resolve: finished 04:22Z, killed. Round 3 (LineNo.First for generators/decorators, prologue/first-instruction/return lines, synthetic/malformed linetables): all correct, no crash; PySpy is less accurate there.
- 57d77a9a opus-1-diffapps: finished 04:49Z, killed. Found 018, plus the C-reentry depth halving (merged into 003). Clean on Signal: jinja2, pydantic v2, dataclasses/attrs, json hooks, re.sub, uvloop, cached_property/lru_cache, sort/pickle callbacks, asyncio chains, thread-pool web app, GIL-released C threads. PySpy showed several of its own inaccuracies (off-by-one leaf lines, mixed caller frames).
- 47c34d29 opus-1-reconfig: finished 04:39Z, killed. Found 017. Rate/timer/line_no/tags/implementation changes across sessions, threads across sessions, fork between sessions, 16 sessions: all correct (except the compounding of 002, noted there).
- fb782481 opus-1-registry: finished 04:54Z, killed. Found 019, 020. Clean: run() raising/SystemExit, Thread subclasses, threading.Timer, ThreadPoolExecutor across sessions, asyncio.to_thread/run_in_executor, threads across sessions, settrace hook calling current_thread(), 60 configure/shutdown cycles with thread churn, daemon thread CPU at exit, 3.14 InterpreterPoolExecutor (apart from 011).
- c51f0028 opus-1-weights: finished 04:23Z, killed. Round 3: SDK own CPU not charged to app stacks under ITimer; cgroup quota/affinity OK for CTimer; fast phase switching skew = kernel (added to 012).
- f0d251e0 opus-1-interplay: finished 04:42Z, killed. Found 015, 016 (+eventlet), merged extras into 001 and 013. Clean: coverage.py CTracer + sysmon core, sys.monitoring, settrace f_lineno jumps, greenlet switching/kill stress, uvloop, ctypes/sort/re callbacks, generators resumed on other threads, odd linetables. Lead (not filed): ~1/20000 samples [dropped: invalid_code_type]/read_errors on 3.12 at 1000 Hz.
- 242ab134 opus-1-pprof: finished 04:06Z, killed. Explored: pprof validity incl. host fuzz of builder (400 seeds), multi-window uploads in all LineNo modes, server round-trip vs grafana/pyroscope:2.3.1 (exact), 120 threads @1000 Hz weights, 1 s windows backlog spill: no bugs.

## Confirmed findings: 20 (every one re-run by opus-1 at least once; files ~/signal-bug-hunt/findings/opus-1/NNN-slug.md + NNN-slug/ scripts)
Highest impact: 016 (gevent), 001 (non-threading threads incl. gevent threadpool), 017 (stale registry/tid reuse), 008 (configure race), 014 (shutdown drops ring backlog), 015 (foreign SIGPROF 7-8x weight), 002 (sub-period CPU lost), 020, 019.
Likely design-limit / kernel classification for the global coordinator: 003, 006, 010, 012, 013.
- 001 CTimer never samples threads not created by threading.Thread (_thread.start_new_thread, native PyGILState threads): their CPU vanishes, no [dropped]
- 002 CTimer loses each thread's CPU tail below one period; threads with < 1 period of CPU never sampled
- 003 stacks deeper than 256 frames become a single [dropped: truncated] frame (design limit, undocumented); on 3.12+ recursion through C hits it at ~126 Python frames (hidden shims counted)
- 004 3.10 + CTimer: SDK _bootstrap_inner wrapper frame (pyroscope/__init__.py) injected in every thread stack
- 005 3.13/3.14: spurious __init__ (__init__:0) init-cleanup shim frame (PySpy has it too)
- 006 ITimer weight lost proportionally above kernel HZ (low)
- 007 Signal silently ignores add_thread_tag / tag_wrapper labels (low, known TODO)
- 008 CTimer race: threads in threading._limbo during configure() are never armed, CPU invisible for the session
- 009 str-subclass co_filename/co_name/co_qualname drops the whole stack to [dropped: resolve_error] (low; PySpy keeps callers)
- 010 samples in short-lived (freed) code objects dropped as [dropped: resolve_error], up to 50% for exec'd snippets (deferred-resolution design consequence)
- 011 3.14 subinterpreters: ~20% resolve_error on create/close, empty-stack samples, caller frames missing (empty/split part = PySpy parity)
- 012 short CPU bursts between sleeps are attributed to the sleep/wakeup line (CTimer), mostly lost (ITimer); kernel timer-expiry skid
- 013 ITimer: CPU of threads blocking SIGPROF (native lib threads, pthread_sigmask) is charged to an idle Python thread's sleep/join stack
- 014 shutdown() builds the final upload before draining the ring: queued samples silently lost (deterministic variant; natural variant needs > 6400 stacks/s)
- 015 foreign SIGPROF (app/another profiler using setitimer ITIMER_PROF) counted as CTimer samples (7-8x CPU); SIGPROF handler installed after configure() silently empties the profile
- 016 gevent monkey-patching: first green threading.Thread exit deletes the main OS thread's CTimer, all later CPU missing (high impact for gevent servers)
- 017 CTimer thread registry keeps entries of exited threads (3.10 pre-existing threads, _DummyThread): after a tid wrap a new thread with that tid is never sampled, a reused ident deletes a LIVE thread's timer mid-session, and a new session arms the stale tid on unrelated threads
- 018 3.11/3.12: samples landing in the C->Python eval-loop entry prologue dropped as read_errors / invalid_code_type (0.05-0.5% in callback-heavy code; low; coordinator verified the 3.11 part)
- 019 CTimer never samples threading.Thread threads started inside a subinterpreter (3.12-3.14; the subinterpreter's threading module is not hooked)
- 020 CTimer deletes a thread's timer before the thread stops running Python: thread-exit cleanup (threading.local __del__, weakref callbacks) CPU is never sampled

## Cross-team overlap noticed (for the global coordinator)
- opus-1 001 ~ opus-2 002 (CTimer non-threading threads); opus-1 002 ~ opus-2 003 (short threads); opus-1 006 ~ opus-2 001 (ITimer undercount; opus-1 006 claims only the >HZ part); opus-1 015 may overlap codex-2 (foreign SIGPROF handlers).

## Unconfirmed leads
- (none open; weights/006 promoted as 014 via its deterministic variant)

## Explored, no bug (from subagent STATUS files)
- resolve: names/files/lines exact in all 3 LineNo modes on 3.10-3.14 for ~48 scenarios (multi-line calls, decorators, lambdas, closures, class/module bodies, exec/eval, unicode 1/2/4-byte names and filenames, 4096-char names, line gaps >127 and 70000, firstlineno 100000, EXTENDED_ARG, comprehensions incl. 3.12 inlined, generators, coroutines, asyncio, async generators, dunders, partial, Python signal handlers, qualname reassignment). Names > 4096 chars -> whole stack resolve_error (documented limit).
- weights: CTimer total vs CPU 0.996-0.999 on 3.10-3.14 at 100/250/1000 Hz, per-thread split within 1-2%, sleeping threads 0, restart sessions clean, oversubscription OK, static tags/report_pid correct. gil_only ignored by Signal (semantic difference). Thread ids/names documented unsupported.
- ITimer ~37-40% low on this VMware host for any workload, same in plain C setitimer -> host kernel, not claimed.

## Final summary
Commit tested: main 6efc471 with the shared manylinux wheels (artifacts/wheels-6efc471). 7 subagents were used (resolve, weights, pprof, interplay, diffapps, reconfig, registry), with at most 3 running at a time.
No crash, panic or ASAN-class issue was found in this focus area, and no pprof encoding or validity bug either: the builder fuzzing and the server round-trip were exact. Name, file and line resolution was exact in all LineNo modes on 3.10-3.14, apart from 005, 009, 010 and 011.
The CTimer thread registry is where most of the bugs are (001, 002, 008, 016, 017, 019, 020): threads that are never armed, armed too late, disarmed too early, or disarmed by mistake.
Merged instead of filed separately: the gevent threadpool and stale-_DummyThread variants went into 001, the C-reentry depth halving into 003, the kernel short-burst baseline into 012, and the masked-thread repro from interplay into 013.
Not reproduced by the coordinator: the natural load-dependent variant of 014 (the host was too loaded); the deterministic variant reproduced.
Nothing was posted to the internet and nothing was pushed or committed.
