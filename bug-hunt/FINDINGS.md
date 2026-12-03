# Signal profiler bug hunt: deduplicated findings

Global coordinator: session 4108ad79. Hunt ran 2026-12-03 03:30Z to 05:30Z (cut from 6 h to 2 h). Commit tested: main 6efc471.
Hunters: opus-1 (profile correctness), opus-2 (missing profiles and environments), codex-1 slot (crashes in the signal-handler path),
codex-2 slot (lifecycle). Both Codex Astra hunters were refused by OpenAI's cyber filter, also with --daybreak-blue, and were
relaunched on Claude Opus at 04:15Z. 44 raw reports in findings/<hunter>/ merge into 31 distinct issues below.
Every entry was reproduced by the sub-hunter and re-run by its hunter. The global coordinator also re-ran C1 (4/4) and C3 (1/1).
Paths are relative to ~/signal-bug-hunt/findings/. Nothing was posted anywhere.

## Crashes in release builds

C1. Go code in the process (cgo or a Go c-shared library loaded with ctypes) aborts with "fatal error: traceback did not unwind completely".
    The SIGPROF handler runs on the interrupted goroutine stack, which is 4-8 KiB and has no guard page. The handler has no SA_ONSTACK or
    sigaltstack, and Go requires SA_ONSTACK for non-Go handlers. 4/4 runs abort at the default 100 Hz with CTimer. Also ITimer, and 3.10 / 3.12 / 3.13 / 3.14.
    codex-1/004-go-cgo-goroutine-stack-corruption.md
C2. SIGSEGV in a thread running close to its stack limit (small threading.stack_size plus C-level recursion). The handler needs about 4-12 KiB
    more than a plain signal handler. Same root cause as C1. 3.10-3.13, both timers. 3.14 is not hit because its recursion guard trips earlier.
    codex-1/003-handler-stack-overflow-small-thread-stacks.md = opus-2/011-signal-handler-stack-overflow-small-thread-stacks.md
C3. ITimer: after os.execv() without shutdown(), the process timer survives into the new program, which SIGPROF then kills
    (exit 155, "Profiling timer expired"). This includes exec of /bin/sh. 3.10-3.14. CTimer is not affected.
    codex-2/004-itimer-execv-kills-new-program.md

## ASAN reports (memory-safety reads; release builds recover through kindasafe but show wrong or dropped samples)

A1. The deferred resolver reads freed PyCodeObjects: heap-use-after-free in Resolver::resolve_stack. It aborts the ASAN build within seconds when exec()-generated
    code is freed, both timers. In release builds the samples are dropped as [dropped: resolve_error] (60-87% of the CPU in short-lived code),
    or credited to the wrong functions. Partly documented ("no object identity" in AGENTS.md and the python-resolve docs), but it breaks asan.md's no-report rule.
    opus-2/004-resolver-reads-freed-code.md + opus-1/010-freed-code-objects-drop-samples.md
A2. 3.11/3.12: the unwinder follows half-linked frames (cframe current_frame is published before frame->previous is written): ASAN stack-use-after-return,
    and impossible stacks in release builds. Related symptoms of the same class (the unwinder trusts a frame chain that CPython is relinking):
    3.10 gen.throw() into yield-from/await gives caller-less stacks (codex-1/005), and 3.11/3.12 samples at C-to-Python entry are dropped as read_errors /
    invalid_code_type (opus-1/018).
    codex-1/001-stale-cframe-frames.md (+ codex-1/005-py310-gen-throw-orphan.md, opus-1/018-py311-samples-at-c-to-python-entry-dropped-read-errors.md)
A3. 3.12 (and 3.11 in release): creating a generator at a data-stack chunk boundary makes the unwinder read the chunk that RETURN_GENERATOR just freed.
    Heap-use-after-free in unwind_thread, with an ASAN abort in 3/3 runs. Release builds drop about 1% of samples as read_errors.
    codex-1/002-return-generator-freed-chunk.md
A4. A fork child of a running CTimer parent exits with daemon threads. The parent's leaked timers then sample threads whose PyThreadState was already freed
    (heap-use-after-free in the SIGPROF handler). 3.10 and 3.12. Follows from M11.
    codex-2/006-asan-fork-child-exit-handler-reads-freed-tstate.md

## Missing profiles

CTimer thread registry (the Linux default timer):
M1. Threads not started by threading.Thread (_thread.start_new_thread, C pthreads calling into Python via PyGILState_Ensure/ctypes) are never sampled. 3.10-3.14.
    opus-1/001-ctimer-non-threading-threads-never-sampled.md = opus-2/002-ctimer-misses-non-threading-threads.md
M2. Each thread's first expiry is a full period of CPU, so every thread loses its sub-period remainder. Threads using under one period
    (thread-per-request servers, many mostly-idle threads) get 0 samples. 3.10-3.14.
    opus-1/002-ctimer-sub-period-thread-cpu-lost.md = opus-2/003-ctimer-short-lived-threads-lose-cpu.md
M3. Under gevent monkey.patch_all(), the first green thread that exits deletes the main OS thread's timer, and all later CPU is missing. High impact for
    gevent users. 3.10-3.14. opus-1/016-gevent-green-thread-exit-deletes-main-thread-ctimer.md
M4. Threads that are starting while configure() runs are never armed (race). 3.10-3.14. opus-1/008-ctimer-threads-starting-during-configure-never-armed.md
M5. If threading.Thread was replaced by a subclass before configure(), the hooks go on that subclass only. threading.Timer and direct
    instances of the original class are never sampled. 3.10-3.14. codex-2/007-ctimer-replaced-threading-thread-class-unsampled.md
M6. Stale registry entries: on 3.10, threads that existed at the first configure never unregister, which leaks timers and sends EINVAL warnings to the next session.
    On 3.10-3.14 the same happens for _DummyThread. A later thread that reuses the tid is never sampled, and a reused ident deletes a live thread's timer.
    opus-1/017-ctimer-reused-tid-of-unregistered-thread-never-sampled.md + opus-2/009-py310-stale-ctimer-tid-reuse.md + codex-2/008-py310-ctimer-timers-armed-for-exited-preexisting-threads.md
M7. In embedded Python, after Py_FinalizeEx and then Py_Initialize, the thread hooks are not reinstalled and worker threads get 0 samples. 3.10-3.13.
    opus-2/006-ctimer-reinit-threads-unsampled.md
M8. threading.Thread threads started inside a subinterpreter are never sampled. 3.12-3.14. opus-1/019-ctimer-threads-started-in-subinterpreters-never-sampled.md
M9. The timer is disarmed before the thread stops running Python, so CPU of thread-exit cleanup (threading.local finalizers) is lost. 3.10, 3.12, 3.14.
    opus-1/020-ctimer-thread-exit-cleanup-cpu-unsampled.md
M10. When timer_create fails (RLIMIT_SIGPENDING exhausted), the thread is silently never sampled: no drop marker, only a log line with enable_logging.
    opus-2/008-ctimer-sigpending-threads-unsampled.md
Fork and lifecycle:
M11. The fork child of a profiling parent cannot start the Signal profiler ("failed to install the signal handler: entity already exists"). The child uploads
    nothing, silently, and the parent's leaked CTimer keeps arming the child's threads. 3.10-3.14, both timers. codex-2/001-fork-child-cannot-configure-signal.md
M12. 3.10-3.12 CTimer: if configure() is called from a non-main thread in a fork child, the main thread is registered under the parent's stale native_id
    and is never sampled. codex-2/005-fork-child-configure-from-thread-stale-native-id.md
M13. shutdown() discards every sample still in the ring buffer: the last <=10 ms of every session, and under heavy load a backlog of seconds.
    Both timers. opus-1/014-shutdown-discards-undrained-ring-backlog.md = opus-2/007-shutdown-discards-undrained-samples.md
Unwind and resolve limits:
M14. Stacks deeper than about 256 frames collapse into a single [dropped: truncated] frame (py-spy keeps them). This limit is not documented. opus-1/003-deep-stacks-over-256-frames-dropped.md
M15. A str subclass used as co_filename / co_name / co_qualname drops the whole stack as resolve_error. opus-1/009-str-subclass-code-strings-drop-whole-stack.md
M16. 3.14 subinterpreter create/close: about 24% of samples are dropped as resolve_error, plus empty-stack samples. opus-1/011-py314-subinterpreter-samples-dropped-and-split.md

## Wrong profiles

W1. ITimer delivers at most one SIGPROF per kernel tick with no overrun count, yet each delivery is weighted as one period. With sample_rate above HZ,
    profiled CPU = true CPU * HZ / rate (0.06 at 10 kHz). The 25-40% loss seen below HZ is probably specific to this VM.
    opus-1/006-itimer-weight-lost-above-kernel-hz.md = opus-2/001-itimer-undercounts-cpu.md
W2. Threads that block SIGPROF (pthread_sigmask, C library worker threads): ITimer charges their CPU to an idle Python thread's stack; CTimer charges
    all of it as one sample at the unblock call site; and with ITimer the idle threads' blocking C calls (nanosleep, poll) fail with EINTR
    in 20-40% of calls. opus-1/013-itimer-charges-sigprof-blocking-threads-cpu-to-idle-thread.md = opus-2/010-sigprof-masked-thread-cpu-misattributed.md
    + codex-2/002-ctimer-blocked-sigprof-cpu-charged-to-unblock-site.md + codex-2/003-itimer-eintr-in-idle-threads.md
W3. SIGPROF from another in-process sampler (setitimer(ITIMER_PROF)) is counted as samples, so the CTimer profile shows about 8x the real CPU.
    A SIGPROF handler installed after configure() silently empties the profile. opus-1/015-foreign-sigprof-counted-as-samples-or-steals-handler.md
W4. The CPU of short bursts followed by sleep is attributed to the sleep/wakeup line with CTimer and mostly lost with ITimer. opus-1/012-short-cpu-bursts-attributed-to-sleep-wakeup.md
W5. 3.10 + CTimer: every threading.Thread stack contains an extra SDK frame, _bootstrap_inner (pyroscope/__init__.py). opus-1/004-py310-ctimer-sdk-wrapper-frame-in-thread-stacks.md
W6. 3.13/3.14: a spurious "__init__ (__init__:0)" frame appears under specialized class instantiation. py-spy shows the same frame, so this is parity, not a regression.
    opus-1/005-py313-init-cleanup-shim-frame.md
W7. gil_only (default True) is silently ignored by Signal, so GIL-released threads are profiled. oncpu=False is rejected, but gil_only is not. opus-2/005-signal-ignores-gil-only.md
W8. add_thread_tag / tag_wrapper return True, but Signal samples carry no labels (a known TODO, but not documented). opus-1/007-signal-ignores-thread-tags.md

## Explored with no bug found (from hunter status files)
- pprof encoding: builder fuzzing and the server round-trip were exact. Name, file and line resolution was exact in all LineNo modes on 3.10-3.14, apart from the items above.
- ASAN 3.10/3.14 up to 10 kHz: RecursionError at the limit, exception groups, async generators, many asyncio tasks, gc/__del__/weakref callbacks, ctypes callbacks.
- Thousands of short-lived threads, ThreadPoolExecutor, daemon threads at exit, shutdown/configure cycles, multiprocessing, 100-150 threads at 5 kHz.
- SIGALRM/SIGUSR1/pthread_kill storms, set_wakeup_fd, faulthandler, SIGSEGV/SIGBUS chaining.
- Not covered: nested kindasafe fault recovery, application sigaltstack, main thread near ulimit -s, musllinux and arm64 (not finished).

## Unconfirmed leads (not counted)
- Empty-stack samples (tstate but no frame) are uploaded, up to about 10% in churn workloads (py-spy skips these).
- PySpy (not Signal) reported about 3x the CPU with an app ITIMER_REAL at 250 Hz plus a Python SIGALRM handler.
