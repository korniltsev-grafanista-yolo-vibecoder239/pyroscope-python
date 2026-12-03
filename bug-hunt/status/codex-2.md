# codex-2 status (updated 2026-12-03T05:21Z) - coordinator now runs on Claude (relaunch); deadline 05:30Z

Focus: lifecycle and process-level behaviour (fork, restart, exit, app signal interplay).

## Active subagents (claude opus-5-5), briefs in ~/signal-bug-hunt/briefs/codex-2-*.md, work in ~/signal-bug-hunt/work/codex-2/TOPIC/
- 92630a04 codex-2-fork: round 1 fork (done: 001, 005, 006); round 2 (04:50Z) CTimer thread-hook robustness (monkeypatched/subclassed Thread, settrace, threads from atexit/finalizers, pool reuse across restart)
- 098ced00 codex-2-exit: round 1 restart/exit (done: 004); round 2 (04:50Z) CTimer thread-exit / tid-reuse / pending-signal races under ASAN
- 2e2cbf61 codex-2-sigapp: round 1 app signals (done: 002, 003, 004 dup); round 2 (04:50Z) subinterpreter lifecycle crashes 3.12-3.14 under ASAN

## Confirmed findings (re-run by codex-2, in findings/codex-2/)
- 001 fork child of a profiling Signal parent cannot configure(): "failed to install the signal handler: entity already exists", child profile 100% missing (3.10-3.14, both timers; PySpy fine); leaked CTimer keeps arming child threads; ProcessPoolExecutor fork workers upload nothing
- 002 CTimer: CPU used while a thread blocks SIGPROF is charged as one huge sample (1+si_overrun) to the pthread_sigmask unblock site (3.10/3.12/3.14)
- 003 ITimer: SIGPROF rerouted to sleeping threads (trigger: a SIGPROF-blocking thread, or mere thread churn) -> EINTR in ctypes nanosleep/poll, signal.pause() returns early (same trigger as opus-1/013)
- 004 ITimer: os.execv while profiling kills the exec-ed program with SIGPROF (exit 155), 3.10-3.14 (ITIMER_PROF survives execve); CTimer fine; found by exit and sigapp independently
- 005 CTimer 3.10-3.12: configure() from a non-main thread in a fork child registers the main thread with the parent stale native_id -> EINVAL, main thread never sampled
- 006 ASAN UAF in signal handler (unwind_thread) in fork children of a running CTimer parent exiting with daemon threads: leaked timers sample tstates freed by Py_FinalizeEx (3.10/3.12; consequence of 001)
- 007 CTimer: threading.Thread replaced by a subclass before configure() -> hooks land on the subclass only; threading.Timer and original-class threads never sampled (3.10-3.14; PySpy/ITimer fine)
- 008 (low) 3.10 CTimer: threads already running at first configure never unregister; timers stay armed after they exit and later sessions log EINVAL per dead tid

## Notes / explored
- exit: F1 variant without exec(): at normal interpreter exit the main <module> code object is freed before pyroscope atexit shutdown while its samples are in the ring -> ASAN UAF on ~all ASAN exits at 1000 Hz (not re-reported, F1). 120 restart cycles CTimer/ITimer: no leaks; double configure, non-main-thread configure/shutdown OK.
- sigapp: faulthandler chaining OK; errno not clobbered; no EINTR without SIGPROF-blocking threads.
- fork: 200 forks at 1000 Hz no crash/hang; shutdown-before-fork then configure OK.

## Unconfirmed leads / side notes
- shutdown() leaves SIGPROF at SIG_IGN instead of restoring the previous disposition (inherited by exec-ed children); deliberate per signal-timer lib.rs, not filed.
- PySpy (not Signal) reported ~3x CPU with an app ITIMER_REAL 250 Hz + Python SIGALRM handler (work/codex-2/sigapp/p5/alarm.py); not investigated.
- 3.10 rare SIGSEGV at finalization with daemon threads also occurs without the profiler (CPython), dead end.

## Final state (05:21Z)
All subagents told to stop at 05:20Z. Round-2 sigapp (subinterpreter lifecycle) produced no confirmed finding by the deadline.
