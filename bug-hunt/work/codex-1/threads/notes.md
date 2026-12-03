# FINAL SUMMARY (codex-1-threads, updated 2026-12-03T05:23Z, commit 6efc471) - finished, no runs active

Filed by the coordinator: my 001 = findings/codex-1/003-handler-stack-overflow-small-thread-stacks,
my 002 = findings/codex-1/004-go-cgo-goroutine-stack-corruption. Round 2 (04:55-05:20Z): no new findings.
Open, unverified (not for filing): fork racing a concurrent shutdown() may leave a CTimer lock held in the child (see Round 2).


Confirmed findings (reproducers re-run, one-command run.sh each):
- 001-handler-stack-overflow-small-thread-stacks.md [crash]: the SIGPROF handler needs ~6-12 KiB of the interrupted
  thread's stack (4 KiB frames array memset at handler entry, rust/crates/python-unwind/src/lib.rs:105, plus kernel
  sigframe; SIGPROF has no SA_ONSTACK, rust/crates/signal-timer/src/lib.rs:45). Threads running close to their stack
  end SIGSEGV inside pyroscope_python_unwind::handler (gdb). 3.10-3.13, CTimer and ITimer, 5/5 vs baseline 0/5 at
  several depths; also on Alpine with the default thread stack. 3.14 not affected (its stack-margin RecursionError).
- 002-go-cgo-goroutine-stack-corruption.md [crash, high]: same root cause, common trigger: Python threads calling a Go
  c-shared library (ctypes/cgo) run Go code on 4 KiB goroutine stacks; the handler writes past them and the Go runtime
  aborts ("fatal error: traceback did not unwind completely"). 4/4 vs 0/4 baseline on 3.10/3.12/3.13/3.14, CTimer at
  the default 100 Hz and up, ITimer too. Go library loaded before configure() (SDK contract respected).

No crash/hang/ASAN beyond known F1 in: thousands of short-lived threads and ThreadPoolExecutor resizing at 5 kHz,
daemon threads burning CPU (Python and GIL-released hashlib) at exit via sys.exit / exception / os._exit / fall-off /
atexit / shutdown() from a thread, shutdown()+configure() cycles with threads running (same timer, mixed CTimer/ITimer
and 100-10000 Hz, configure/shutdown from short-lived threads), fork / fork+exec / fork+configure / fork+sys.exit /
multiprocessing fork pools, 100-150 threads at 5 kHz with GIL contention (ring pressure), logging/json/malloc-heavy
threads. Matrix: release 3.10/3.11/3.12/3.14 CTimer, 3.12/3.13 ITimer; ASAN 3.14 CTimer and ASAN 3.10 ITimer.
ASAN hits seen were all F1 (resolver reading module code objects freed after import or by SystemExit).


Round 2 (04:55-05:20Z, after coordinator verified 001), no new confirmed findings:
- New scenarios in s.py: exitburn (64 threads burning CPU right up to exit, half daemon: pending SIGPROF during
  thread teardown), finburn (no shutdown(); 12 Python + 6 GIL-released hashlib + 6 sleeping daemon threads at
  interpreter finalization), deepring (64 threads x 220-frame stacks at 10 kHz to fill the ring).
  Runs: ASAN 3.12 CTimer 10 kHz, ASAN 3.14 ITimer 10 kHz, release 3.13 CTimer 10 kHz. exitburn, finburn and the
  exit/cycle scenarios finished with 0 failures. A few runs timed out (rc=124, killed before printing anything:
  short, deepring) while host load was 98-149 on 16 cores. Not attributable, not reported. Containers stopped at 05:21Z.
- Code review, deadlocks: the handler takes no locks and does not allocate. shutdown() detaches the GIL before
  joining (rust/src/ffikit.rs:138), and the sampler thread never takes the GIL. Hypothesis, NOT reproduced: fork()
  from one thread while another thread's shutdown() is tearing down the sampler (detach() holds TIMER, session drop
  holds the SharedTimer mutex while deleting the per-thread timers) leaves the lock held in the child. The child's
  next threading.Thread start (register_thread, rust/src/signal_backend.rs:193) would then block forever with the
  GIL held. at_fork_after_in_child (rust/src/lib.rs:48) does not reset signal_backend::threads. My harness
  (harness/forksd.py) produced no output: the 900 s run timed out under the extreme host load, so this stays an
  unconfirmed lead.

Unconfirmed lead (missing-profile, not crash, not pursued): _DummyThread registers via the _set_native_id hook but is
never unregistered (no _delete), so its dead tid keeps a CTimer entry; if that tid is reused by another thread,
Timer::thread_created is a no-op for it (rust/crates/signal-timer/src/lib.rs, Entry::Vacant only).

# codex-1-threads notes (commit 6efc471)

Harness: h/s.py (scenarios), h/loop.sh (in-container loop), h/drun.sh IMAGE WHEELDIR TIMER RATE "SCENS" SECS N TIMEOUT [OUTDIR].
Scenarios: short, short_nojoin, exit_{sysexit,raise,osexit,fall,atexit,fromthread}, cycle, fork, fork_exec, fork_cfg, fork_sysexit, mp, ring, locks.

## Log
- 04:28Z matrix m1: 3.12 + 3.14 CTimer 5000 Hz, 4 s x 4 runs per scenario.
- ring with 300 threads timed out at 60 s, but the no-profiler baseline times out the same way
  (thread start under GIL contention is quadratic) -> harness issue, fixed with a start barrier. Not a bug.
- Code review: handler path = PyGILState_GetThisThreadState (pthread_getspecific) + kindasafe reads + try-locked ring;
  no malloc, no TLS, no mutex. Thread hooks lock order TIMER -> LIVE -> SharedTimer -> threads is consistent
  (register/unregister/attach/detach/session drop). atexit hook drops the agent, so exit paths shut down.
  Fork after configure is documented unsupported (warning + TODO in rust/src/lib.rs:49).
- 04:30-04:40Z matrices m1 (3.12/3.14 CTimer, 3.13 ITimer) and m2 (3.10 CTimer): all scenarios 0 failures
  (short-lived threads, pool resizing, daemon threads at exit, sys.exit/raise/os._exit/atexit/shutdown-from-thread,
  shutdown/configure cycles incl. mixed timers/rates and configure/shutdown from threads, fork/fork+exec/fork+configure,
  multiprocessing fork pools, 150-thread ring pressure, logging/json/malloc-heavy threads).
- FINDING 001: handler needs ~6-12 KiB of the interrupted thread's stack (4 KiB frames array + sigframe, no SA_ONSTACK):
  threads near their stack end SIGSEGV in pyroscope_python_unwind::handler on 3.10-3.13 (3.14 immune via its stack margin).
- ASAN 3.14 'short' hit heap-use-after-free in Resolver::resolve_stack on a module code object freed after import
  (allocated by marshal in import_find_and_load) = known F1, not re-reported. Hoisted imports in s.py.
- 04:41Z next: Go c-shared library (goroutine stacks are small and unguarded; Go requires SA_ONSTACK for foreign handlers).
- 04:43-04:47Z FINDING 002: Go c-shared library + Signal profiler -> Go runtime abort ("traceback did not unwind
  completely", stack=[4 KiB]) 4/4, baseline 0/4, CTimer at 100/1000/10000 Hz and ITimer, 3.12/3.13/3.14.
  Same root cause as 001 (no SA_ONSTACK + 4 KiB on-stack frames), much more common trigger.
- ASAN 3.14 CTimer (11 scenarios x3) clean after hoisting imports; ASAN 3.10 ITimer: exit_sysexit/exit_fall
  heap-use-after-free in resolve_stack on the __main__ module code freed by SystemExit traceback dealloc = F1 class.
- 04:52Z dead end: SIGPROF inside faulthandler.register(SIGUSR1, all_threads=True) handler on its sigaltstack:
  baseline without profiler already segfaults 3/4 (faulthandler dump vs thread churn), so not attributable.
- harness copy: harness/ (s.py scenarios, loop.sh, drun.sh, stk.py/stkloop.sh, golib/, alt.py).
