# codex-1 status (updated 2026-12-03T05:24Z (final)) - coordinator 55f6318c (Claude relaunch), deadline 05:30Z

Focus: crashes in the signal-handler-time path (python-unwind, kindasafe, signal_sampler, ringbuffer).
Previous codex sessions (1cd0bfcb, e35aebb2) produced no findings.

## Subagents (claude opus-5-5), spawned 04:22Z, all finished by 05:23Z and killed
- 53f7a769 codex-1-frames: frame churn while SIGPROF lands (generators/coroutines/exceptions/RecursionError/C callbacks/gc), ASAN 3.10/3.12/3.14 + release
- b3564ce4 codex-1-threads: thread churn, thread exit vs pending signal, finalization with timers firing, fork, ring buffer full, deadlocks
- bd863078 codex-1-nested: small thread stacks / handler stack use, SIGPROF inside Python signal handlers, faulthandler, nested fault recovery, async-signal-safety (errno)

Work dirs: ~/signal-bug-hunt/work/codex-1/<topic>/

## Confirmed findings
- 001 3.11/3.12 unwinder reads uninitialised cframe.current_frame in eval prologue: ASAN stack-use-after-return + 0.01-2% garbage stacks (frames sub-hunter; verified 04:35Z)
- 002 3.11/3.12 RETURN_GENERATOR frees the data-stack chunk before unlinking the frame: ASAN heap-use-after-free in unwind_thread, ~1% read_errors drops in release (frames; verified 04:42Z)
- 003 SIGPROF handler puts a 4 KiB frame buffer on the interrupted stack (no SA_ONSTACK): SIGSEGV for threads within ~6 KiB of stack end, 3.10-3.13, both timers, low severity (threads 001; verified 04:42Z)
- 004 same root cause as 003, high impact: any Go c-shared/cgo library called from Python aborts (Go "traceback did not unwind completely") at default 100 Hz CTimer, also ITimer, 3.10-3.14 (threads 002; verified 04:48Z)
- 005 3.10 throw() into yield-from/await chain: tstate->frame briefly a generator frame with f_back NULL, ~0.5% caller-less stacks, both timers, low (frames 003; verified 05:20Z)

## Unconfirmed leads
- nested UNCONFIRMED-app-segv-longjmp-blocks-sigprof: inconclusive (the test library segfaults even without the profiler), abandoned
- threads: fork racing a concurrent shutdown() may leave a CTimer lock held in the child (not reproduced reliably)
- frames 002: 3.13/3.14 not affected because they cache the popped chunk (datastack_cached_chunk) instead of freeing it

## Rejected as duplicates
- nested/001 handler stack overflow (= 003), nested/002 uninitialized cframe (= 001)

## Explored, no bug (from sub-hunter notes)
- frames: ASAN 3.10/3.14 both timers up to 10 kHz: RecursionError at limit, exception groups, async generators, asyncio many tasks, gc/__del__/weakref callbacks, ctypes callbacks. Only F1 hits.
- threads: thousands of short-lived threads, ThreadPoolExecutor resizing, daemon threads at exit (sys.exit/exception/os._exit/atexit/shutdown from thread), shutdown+configure cycles, fork/fork+exec/multiprocessing, 100-150 threads at 5 kHz ring pressure. Only F1 hits.
- nested: SIGALRM/SIGUSR1/pthread_kill storms, siginterrupt, set_wakeup_fd, faulthandler storms (CPython races also without profiler), SIGSEGV/SIGBUS chaining, errno/TLS/allocation in handler path.
- Not covered: nested kindasafe fault recovery, app sigaltstack, main thread near ulimit -s.
