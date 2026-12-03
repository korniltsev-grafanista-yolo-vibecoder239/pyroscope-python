# codex-2 sigapp status
04:27Z started. Code read: SIGPROF handler installed SA_SIGINFO|SA_RESTART (rust/crates/signal-timer/src/lib.rs:45); kindasafe chains previous SIGSEGV/SIGBUS handlers copying flags.
Current: writing probes for CTimer SIGPROF-blocked weight dump, faulthandler chaining, errno, EINTR battery.
04:31Z findings written: 001 (CTimer: CPU while SIGPROF blocked charged to unblock site, 3.10/3.12/3.14, 6/6), 002 (ITimer: SIGPROF-blocking thread -> EINTR in idle threads' ctypes nanosleep/poll, 4/4; same mechanism as opus-1/013).
Dead ends: faulthandler.enable() before configure: segv/bus/abort/3.10 C-stack overflow all print faulthandler tracebacks with correct rc under both timers (3.12, 3.10). errno: C probe 600k checks per config, 0 clobbers (3.10/3.12, both timers). EINTR battery without blocking threads: 0 EINTR at 1000 Hz (signal generated at return to user mode).
Next: app SIGALRM/ITIMER_REAL Python handlers sampled, signal.pause, set_wakeup_fd/asyncio, ITIMER_VIRTUAL.
04:35Z finding 003: ITimer + os.execv (no fork) -> new program killed by SIGPROF rc=155, 8/8, 3.10-3.14; CTimer/shutdown-first fine.
Dead ends: ITIMER_VIRTUAL handler-rate undercount also without profiler (VM accounting). App SIGALRM Python handler stacks structurally correct under both timers (ITimer total low = known F5).
Side lead (not Signal): PySpy reported 8.97 s for 3 s CPU with an app ITIMER_REAL at 250 Hz + Python handler (p5/alarm.py, PYRO_IMPL=pyspy); not investigated.
Profiler threads do not mask SIGPROF (no sigmask calls in rust/), so 002 needs an app thread that blocks SIGPROF.
04:37Z 002 extended: signal.pause() returns early (0.01-0.12 s instead of 2 s) under ITimer with a SIGPROF-blocking worker, 2/2.
04:39Z 003 extended with restart_self.py (os.execv(sys.executable, sys.argv) restart pattern dies during interpreter startup, 3/3; CTimer 3/3 OK).
Dead ends: SA_RESETHAND SIGSEGV handler before configure -> configure returns False and logs UnsupportedPreviousHandler with enable_logging (by design). CTimer exec chain 150 generations at 1000 Hz: no SIGPROF kill.
Observation (not reported, low): shutdown() sets SIGPROF to SIG_IGN (rust/crates/signal-timer/src/lib.rs:63-75) instead of the previous disposition; inherited by exec'd children.
04:41Z 002 broadened: thread churn alone (no masking) gives EINTR in sleeping main thread under ITimer at 100 and 1000 Hz on 3.10/3.12/3.14 and 1/3 early signal.pause(); CTimer 0.
04:43Z 001 extended with blocked_thread_exits.py (thread that blocks SIGPROF loses all CPU silently, no dropped bucket). Checked: no TLS in SIGPROF handler / kindasafe (no lazy-TLS malloc deadlock).
04:44Z checked: under ITimer, subprocess.run (vfork), preexec_fn (fork), os.system, fork+execv children are NOT killed (interval timers not inherited by fork) -> 003 is specific to exec without fork.

## Final summary (04:44Z)
Findings (all reproduced, reproducers + FINDING.md in this directory):
- 001-ctimer-blocked-sigprof-cpu-charged-to-unblock-site [wrong/missing-profile]: CTimer charges all CPU a thread used while SIGPROF was blocked to the pthread_sigmask unblock call (1 + si_overrun weight), 3.10/3.12/3.14, 6/6; a thread that stays blocked until exit loses its CPU silently. CTimer counterpart of known opus-1/013.
- 002-itimer-eintr-in-idle-threads [app-visible behaviour change]: ITimer SIGPROF rerouted to sleeping threads -> ctypes nanosleep/poll EINTR (20-40% of calls with a SIGPROF-blocking worker; a few per 4 s with mere thread churn at 100 Hz) and signal.pause() returning early; 3.10/3.12/3.14; CTimer and no-profiler 0. Same kernel mechanism as opus-1/013, new symptom.
- 003-itimer-execv-kills-new-program-with-sigprof [crash]: ITimer + os.execv (restart-in-place, no fork) kills the new image with SIGPROF (rc 155) because ITIMER_PROF survives execve while the disposition resets to SIG_DFL; 11/11 on 3.10-3.14; ITimer is the default off Linux. CTimer, PySpy, shutdown-first all OK.
Dead ends: EINTR without rerouting (0 at 1000 Hz, many syscalls); errno clobbering (0/600k); faulthandler chaining (segv/bus/abort/C stack overflow all OK); SA_RESETHAND prior handler (configure returns False + logs, by design); ITIMER_VIRTUAL app timer (VM accounting, same without profiler); app SIGALRM Python handler stacks OK; CTimer exec chain OK; no TLS in handler.
Unconfirmed / side leads: PySpy reported ~3x CPU (8.97 s for 3 s) with app ITIMER_REAL at 250 Hz and a Python SIGALRM handler (p5/alarm.py PYRO_IMPL=pyspy), not a Signal bug, not investigated. shutdown() leaves SIGPROF = SIG_IGN (inherited by exec'd children), low impact.
04:50Z 002: added repro_churn.sh one-command reproducer; fixed pause_churn.py (SIGALRM could land on worker and hang the control); ITimer early pause 3/3. Coordinator: 003 merged with codex-2-exit, no more work on it. Dead end: faulthandler.register(SIGUSR1) altstack dumps hammered at 1000 Hz sampling, 3.10/3.12/3.14 both timers, no crash.
04:51Z final update: repro_churn.sh verified end to end (output saved in 002 dir). 003 merged by coordinator into codex-2-exit's finding; untouched since. Angles exhausted; stopping.

## Subinterpreter angle (coordinator request 04:50Z), p11/
Scripts: p11/subi_stress.py + p11/run.sh (run.sh asan|release PYVER TIMER; env MODE=plain|threads|legacy SECS NTHREADS SAMPLE_RATE).
6 (release) / 4 (ASAN) threads loop create -> run_string/exec (code + exec()-defined funcs + json/re imports; MODE=threads also
starts 2 threads inside the subinterpreter) -> destroy, main thread spins, Signal at 1000 Hz.
- ASAN 3.12 and 3.14, CTimer and ITimer, plain and threads: 8/8 abort within seconds with heap-use-after-free READ in
  Resolver::resolve_stack, freed by subinterpreter init (3.12: PyImport_ImportFrozenModuleObject in new_interpreter) or
  _Py_Dealloc (3.14). This is known F1 (resolver reads freed code objects); new only as a trigger: simply creating
  subinterpreters makes any ASAN run fail. Because ASAN halts on the first report, it masks anything behind F1.
  Logs: p11/logs/asan-3.12-CTimer-plain.log, asan-3.14-CTimer-plain.log.
- Release wheels 3.12 / 3.13 / 3.14 x CTimer / ITimer x plain / threads / legacy(shared GIL), 10 s, 6 threads, 1000 Hz:
  18/18 rc=0, no crash, hang or panic, 0 errors. 3.12 legacy only 1 cycle per thread, but identical without profiler (not a bug).
- Not done (ran past the cutoff): configure()/shutdown() from inside a subinterpreter; decoding profiles for garbage frames.
No new finding from this angle. 05:21Z stopping.

## FINAL (05:21Z, stopped on coordinator request; no runs in progress)
Findings in this directory:
- 001 CTimer: CPU used while a thread blocks SIGPROF is charged to the pthread_sigmask unblock site; a thread blocked until exit loses its CPU silently. 3.10/3.12/3.14, 6/6.
- 002 ITimer: SIGPROF rerouted to sleeping threads -> ctypes nanosleep/poll EINTR and early signal.pause(), with an app SIGPROF-blocking thread or plain thread churn. One command: 002-itimer-eintr-in-idle-threads/repro_churn.sh [PYVER]. 3.10/3.12/3.14.
- 003 ITimer + os.execv kills the new image with SIGPROF (merged by coordinator with codex-2-exit's finding).
Subinterpreters (p11): ASAN aborts only on known F1 (subinterpreter creation is a trigger); release 18/18 clean. Not done: configure/shutdown inside a subinterpreter.
