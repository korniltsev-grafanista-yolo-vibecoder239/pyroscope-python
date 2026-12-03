# codex-2-exit status (updated 2026-12-03T05:24Z, FINAL)

Scratch: ~/.cache/codex-2-exit/ (s/ = in-container scripts, w/ = harness workloads, log-*.txt and o-*/ fin-*/ = loop outputs).

## Findings
- 001-itimer-survives-execv-kills-new-program: ITimer + os.execv (no shutdown) -> exec-ed program killed by SIGPROF
  ("Profiling timer expired", rc 155). 25/25 on 3.10-3.14 + /bin/sh variant 2/2. CTimer and PySpy unaffected.

- 002-py310-ctimer-timers-armed-for-exited-preexisting-threads (low): on 3.10 threads already running at the first CTimer
  configure never unregister; 50 exited threads -> 50 POSIX timers stay armed until shutdown, and every later configure logs
  50 'failed to start the timer of thread N: EINVAL' for the stale tids. 4/4 on 3.10, 0 on 3.12/3.14.

## CTimer thread-exit / churn angle (coordinator request, 04:50-05:22Z)
- Serial churn (8-thread batches, 2-12 ms CPU each, normal return / exception / sys.exit), 1000 Hz, ~800 threads per run:
  release 3.10/3.12/3.14 + ASAN 3.12/3.14 x4 runs (~7000 threads): no ASAN report, no crash; /proc/self/timers equals live
  registered threads throughout, 0 after shutdown. No [dropped:*] samples. Attribution correct: every stack is the full
  _bootstrap..run;<own thread function>;spin stack of the thread that ran it; the long-lived thread gets 100% of its
  thread_time (8.03 of 8.035 s on 3.12).
- Parallel churn (32 threads at a time hashing with the GIL released, ~15-19k threads per run, 1000 Hz): release 3.10 x3,
  ASAN 3.12/3.14: clean, timers back to 1 at idle, 0 after shutdown.
- Churn threads under-counted: 79% at 1000 Hz (1.5 ms lost per thread). Controlled test (sequential threads spinning exactly
  N ms): at 100 Hz the loss is exactly the known F3 floor(cpu/period) (15 ms -> 2.0 of 3.0 s, 25 ms -> 4.0 of 5.0 s, 10 ms ->
  0.05 of 3.0 s); at 1000 Hz (HZ=1000) 10 ms threads get 88% (about 1.2 periods lost per thread), i.e. the F3 remainder plus
  roughly one tick of expiry-detection latency lost when the exiting thread deletes its timer. Recorded as an F3
  quantification, not a new finding.
- tid reuse could not be forced: pid_max is 4194304, and a nested user+pid namespace (to set a per-namespace pid_max) is
  refused inside docker (uid_map write EPERM). I did not use privileged containers, to keep the shared host safe. Not tested.

## Explored (no new bug)
- Exit without shutdown, ASAN 3.10 CTimer / 3.12 ITimer / 3.14 CTimer, 6 busy daemon threads + thread churn, 30 iterations x
  modes sys.exit / return / raise / KeyboardInterrupt / os._exit / atexit CPU work / shutdown-then-exit (630 runs): exit codes
  correct; only ASAN report kind is the known F1 heap-use-after-free in Resolver::resolve_stack.
  NOTE (F1 variant, not re-reported): no exec() needed - at ordinary exit the main script's <module> code object
  (3.10: frame_dealloc; 3.14: func_dealloc of the module function, from _Py_HandleSystemExit / after the run) is freed before
  pyroscope's atexit shutdown while its samples are still in the ring. At 1000 Hz with the main thread busy until exit it
  fired on nearly every ASAN exit; with the main thread idle 150 ms before exit still ~1-3%.
  Evidence: ~/.cache/codex-2-exit/evidence/f1-exit-variant-3.10/ (exec thread present there too; later runs without it).
- 120 configure/shutdown cycles alternating CTimer/ITimer with pre-existing busy threads (3.12), 40 ITimer cycles then CTimer
  (3.10): no fd/thread/POSIX-timer/RSS leak; final CTimer session profiles pre-existing threads, a thread started mid-cycles
  and a new thread equally (full stacks, weights ~= process CPU).
- 200 cycles alternating timers + thread churn under ASAN 3.12/3.14, then a final CTimer session: no ASAN report, exit 0, no fd/timer leak.
- 1000 back-to-back configure/shutdown cycles (no sleep, timer switching every 3, busy threads + churn), release 3.12/3.14: 0 failures, no hang, fds/tasks/timers stable, RSS +6-10 MB flattening (allocator, not a clear leak).
- Signal CTimer -> PySpy -> Signal ITimer -> Signal CTimer in one process (3.13): every session profiles the worker with full stacks; ITimer shortfall = known F5.
- configure() from a non-main thread, double configure (returns False), shutdown() from another thread, 30 cycles under
  thread churn (3.10, 3.14 CTimer): OK. Short churn threads missing = known F3.
- atexit CPU work + busy daemon thread + sys.exit/KeyboardInterrupt (3.12): atexit work profiled and uploaded, matches PySpy.
- Profiler restarted from an atexit handler that runs after pyroscope's atexit (SIGPROF during Py_FinalizeEx, __del__ work,
  daemon threads), release 3.10/3.13/3.14 CTimer, 3.12 ITimer, 150 iterations each: 3.12-3.14 clean; 3.10 1/150 SIGSEGV but
  the same script with the profiler disabled also SIGSEGVs (1 in 43) -> CPython 3.10 daemon-thread finalization, dead end.
- Daemon thread inside shutdown() (slow server) while main exits (3.12 Signal CTimer and PySpy, 5 each): no crash; at_exit
  sees Busy and the final upload is lost, same for PySpy (agent-level, not Signal-specific).
- CTimer + os.execv at 1000 / 10000 Hz: 120/120 OK; CTimer os.execv from a non-main thread with 4 busy threads at 10 kHz: 40/40 OK.
- (after coordinator note: 001 execv merged with the sigapp duplicate)
- atexit CPU work on the main thread + busy daemon thread, CTimer, 3.10/3.13/3.14 (plus 3.12 earlier): atexit work profiled
  and uploaded on all versions, main/daemon/atexit weights match process CPU (3.10 extra _bootstrap_inner:233 = known SDK frame).
- Rust logging is pretty_env_logger (no GIL), so Rust threads logging during finalization are not a hazard.
- Exit-time upload time range: duration_nanos matches the session length (1.51 s for 1.5 s).
- Exit latency at 1000 Hz with 4/64 busy threads (3.12, CTimer/ITimer/PySpy): exit at most ~1.3 s after main ends (upload to a
  refused port). A run that looked like a 20 s stall was CPython starting 64 threads under GIL contention (PySpy too), not exit.

## Unconfirmed leads / notes
- After shutdown() SIGPROF stays SIG_IGN (signal-timer lib.rs Drop) and is inherited by exec-ed children; a pre-existing app
  SIGPROF handler is not restored. Design choice documented in code; overlaps sigapp topic. Not reported.

## Final summary (2026-12-03T05:24Z, work stopped)
New reproduced bugs:
- 001 ITimer: os.execv without shutdown -> exec-ed program killed by SIGPROF (all of 3.10-3.14, 25/25; CTimer/PySpy unaffected).
  Coordinator merged it with the sigapp duplicate.
- 002 Python 3.10 CTimer: threads already running at the first CTimer configure never unregister -> their timers stay armed
  after they exit (50/50 until shutdown) and their dead tids give one EINVAL warning each on every later configure. Low severity.
Notes for known findings: F1 is triggered by an ordinary sys.exit/return (main <module> code freed before the atexit
shutdown), and that is far more common than exec(). F3 at 1000 Hz (= kernel HZ) loses about one extra tick per exiting thread
beyond the period remainder.
Clean: exit modes without shutdown under ASAN (630 runs), finalization with a live profiler, 120-1000 restart cycles with
timer switching, non-main-thread and double configure, shutdown races, atexit work profiling, CTimer exec, heavy CTimer
thread churn (~7k serial threads under ASAN, ~15-19k parallel threads per run) with correct attribution and no timer leaks.
Not tested: tid reuse (couldn't lower pid_max without a privileged container).
No containers running; nothing posted, pushed or committed.
