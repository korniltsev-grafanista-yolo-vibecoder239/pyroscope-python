# codex-1-nested notes (sub-hunter, Claude session)

## FINAL (05:23Z): no unique findings from this sub-hunt
- 001-sigprof-handler-stack-overflow: DUPLICATE of findings/codex-1/003 (4 KiB on-stack frame buffer, no SA_ONSTACK). My extra data: 3.12 plain-signal
  baseline survives depth <= 86, profiler crashes at 81-86 (both timers, 3/3); 3.10 62-66, 3.11 93-97, 3.13 84-88; 3.14 not affected.
- 002-uninitialized-cframe-current-frame: DUPLICATE of findings/codex-1/001 (3.11/3.12 eval prologue window). ASAN 3.12 8/8 runs, 0 without profiler, 0 on 3.10/3.14.
- UNCONFIRMED-app-segv-longjmp-blocks-sigprof/: inconclusive lead, do not file. The test library's own no-profiler baseline segfaults.
- Explored, nothing attributable to the profiler: signal storms (SIGALRM, SIGUSR1, pthread_kill, siginterrupt, set_wakeup_fd) on release 3.11/3.12/3.14 and ASAN 3.10/3.12/3.14;
  faulthandler enable before/after, register and dump_traceback_later storms (crashes and ASAN reports also happen without the profiler, CPython race);
  SIGSEGV/SIGBUS chaining to faulthandler/SIG_DFL; errno/TLS/allocation in the handler path; 3.14 small-stack RecursionError loops.
- Not done: nested kindasafe fault recovery, app sigaltstack (possibly overlaps findings/codex-1/004), main thread near ulimit -s (same mechanism as 003).

Commit tested: main 6efc471, prebuilt wheels from ~/signal-bug-hunt/artifacts. Scripts: scripts/ (dock.sh, storm.py, loop.sh, stack.py, bisect.sh). Raw logs: runs/.

## FINAL SUMMARY (2026-12-03 ~04:55Z)
UPDATE 05:21Z (after coordinator feedback): 001 is a DUPLICATE of codex-1/003 (threads sub-hunter); not pursued further.
002 is a DUPLICATE of codex-1/001 (frames sub-hunter, 3.11/3.12 eval prologue window); dropped. UNCONFIRMED-app-segv-longjmp-blocks-sigprof/ is an ABANDONED, INCONCLUSIVE lead, not a finding (see below).
Two reproduced findings, each with a one-command run.sh:
- 001-sigprof-handler-stack-overflow.md [crash, low/medium]: the SIGPROF handler's 4 KiB on-stack frame buffer (python-unwind/src/lib.rs:105, no SA_ONSTACK)
  makes threads within ~4 KiB of their stack limit SIGSEGV only with the Signal profiler. 3.10/3.11/3.12/3.13, ITimer+CTimer, deterministic
  (base passes, profiler crashes in every run of the band); gdb: fault at pyroscope_python_unwind::handler+12 stack probe. 3.14 not affected.
- 002-uninitialized-cframe-current-frame.md [ASAN]: on 3.12 (3.11 same CPython code, untested) SIGPROF landing in the _PyEval_EvalFrameDefault prologue
  (ceval.c 687 publishes tstate->cframe, 707 sets cframe.current_frame) makes the unwinder walk an uninitialized pointer: ASAN stack-use-after-return in
  unwind_thread, 8/8 runs both timers; 0 without profiler, 0 on 3.10/3.14. No visible release-profile corruption at 1 kHz.
Everything else in this topic (signal storms, faulthandler, chaining, errno, 3.14 small stacks) found nothing attributable to the profiler.

## Candidate findings
- 001-sigprof-handler-stack-overflow: SIGPROF handler keeps a 256-frame (4 KiB) buffer on the interrupted thread's stack; threads within ~4 KiB
  of their stack limit segfault only with the Signal profiler (3.10/3.11/3.12/3.13 confirmed, both timers, deterministic; gdb: SIGSEGV at handler+12 stack probe). 3.14 not affected (CPython 3.14 stack-limit margins).

- 002-uninitialized-cframe-current-frame: see summary.

## Angles explored
- Handler stack use (static disassembly of release cp314 .so): pyroscope_python_unwind::handler sub rsp 0x1010 + 3 pushes, signal_handler 0x50+5 pushes,
  unwind_thread frame; kernel sigframe AT_MINSIGSTKSZ=3376 on this host (no AVX-512). No TLS (__tls_get_addr) or allocation in the handler path;
  calls are memset, PyGILState_GetThisThreadState (pthread_getspecific, no errno), kindasafe reads, ring push. errno clobbering: nothing in the path sets errno on the success path.
- Signal storms with Python handlers (release 3.14 and ASAN 3.14, both timers, 8 s, 5 kHz): SIGALRM ITIMER_REAL 0.5 ms with nested Python work + exceptions,
  SIGUSR1 storm from a forked child, pthread_kill storm to all threads, faulthandler.register(SIGUSR2) storm, faulthandler.dump_traceback_later(0.5 ms, repeat),
  faulthandler.enable before/after configure, siginterrupt, set_wakeup_fd: no profiler crash or ASAN report attributable to the profiler.
  ASAN stack-use-after-return in CPython faulthandler dump_traceback (traceback.c:1151) with fhreg/dtl: CPython faulthandler all-threads race; baseline without profiler running.
- 3.14 small-stack threads (56/64/128 KiB) recursing to RecursionError via C (repr / sorted key) 8 s x 4 runs, both timers: no crash.

- SIGSEGV/SIGBUS chaining after configure (3.12, both timers): ctypes.string_at(1), os.kill SIGSEGV, pthread_kill SIGBUS, with and without
  faulthandler enabled before configure: all reach faulthandler (Fatal Python error + traceback) or SIG_DFL, exit 139/135. Correct.
- faulthandler.register/enable altstack is 16880 B on 3.10-3.14 (and ASAN 3.14); USR2 frame + faulthandler_user + SIGPROF frame + ~4.5 KiB handler fits (~4 KiB spare);
  would only overflow with a nested kindasafe fault on top, not reproduced.
- ASAN reports with fhreg/dtl (stack-use-after-return in dump_traceback, heap-use-after-free in tstate_is_freed, traceback.c): reproduced WITHOUT the profiler
  (runs/fh-baseline-asan314.log) -> CPython faulthandler, not ours.
- errno/EINTR: handler path does not set errno; SA_RESTART set. EINTR from non-restartable syscalls is generic to any in-process SIGPROF profiler, not filed.

- Release 3.11/3.12 storms at 10 kHz (alrm_nest usr1 pkill_nest fhreg fh_before_alrm siginterrupt_alrm wakeup_alrm, 2x8 s, both timers): only fhreg
  (faulthandler.register(SIGUSR2, all_threads=True) storm) segfaults, 5/8 with profiler, and 3/8 WITHOUT profiler (runs/base312) -> CPython faulthandler
  all-threads dump race, not ours. ASAN 3.10/3.12/3.14 storms: only 002 (3.12) and the CPython faulthandler reports.

- 001 extra data (plain-signal baseline vs profiler, 64 KiB thread, repr chain, 3/3 per cell): 3.12 base survives depth <= 86, profiler crashes 81-86
  (both timers), all pass at <= 80; i.e. ~6 levels * ~650 B = ~4 KiB beyond what a plain CPython SIGPROF handler costs. 3.10 62-66, 3.11 93-97, 3.13 84-88.
- Unfinished lead (05:00Z, not verified): kindasafe install() adds SIGPROF to the sa_mask it inherits from a previous app SIGSEGV handler
  (kindasafe_init/src/lib.rs install: sigaddset(&new.sa_mask, SIGPROF)). If an app handler with SA_NODEFER recovers by longjmp (glibc setjmp does
  not save the mask), SIGPROF may stay blocked on that thread after recovery, so the profiler would silently stop sampling it. I wrote a test
  (UNCONFIRMED-app-segv-longjmp-blocks-sigprof/: segvlib.c, workload.py), but the NOPROF baseline also segfaults, so the test library is broken.
  The profiler run's segfault therefore proves nothing. Unconfirmed: do not report.
- Not done (time): nested kindasafe fault inside SIGPROF (no reliable way to make the unwinder fault without corrupting interpreter state),
  app sigaltstack with SA_ONSTACK handler, main thread near ulimit -s (same mechanism as 001/codex-1-003).
- ASAN 3.10 and 3.12 storm scenarios were run (runs/storm-asan310.log 32 ok, runs/storm-asan312.log 31 ok + 1 = finding 002).

## Dead ends / notes
- storm.py usr1 initially died from Python-handler recursion (script artifact, fixed with reentrancy guard; baseline also died).
