# codex-2 sub-hunt: app signal interplay (TOPIC=sigapp)

Read ~/signal-bug-hunt/briefs/codex-2-common.md first and follow it.

Focus: interaction of the Signal profiler with application signal usage, CPython 3.10-3.14, CTimer and ITimer.
Angles (foreign SIGPROF/setitimer(ITIMER_PROF) and SIGPROF blocking under ITimer are already known; skip those):
- EINTR fallout in the application: SIGPROF interrupting syscalls. Python wraps most with PEP 475 retries, but check
  calls that do NOT retry or surface errors: ctypes calls of libc read/write/nanosleep/sem_wait/poll/connect/accept,
  os.read on pipes, socket timeouts, select/poll/epoll with timeouts (timeout drift), time.sleep accuracy,
  subprocess.communicate, sqlite3, threading.Lock.acquire(timeout), queue.get(timeout), signal.sigwait/sigtimedwait,
  signal.pause, os.waitpid, file reads on FIFOs. Does the handler use SA_RESTART? Compare with no profiler.
  A real bug is an app-visible error/behaviour change (InterruptedError raised, short reads, wrong results).
- faulthandler.enable() before configure (it installs SIGSEGV/SIGBUS/SIGABRT handlers; does kindasafe chaining keep
  faulthandler working, and do real crashes still produce faulthandler tracebacks?); faulthandler.dump_traceback_later;
  app SIGALRM handlers and signal.setitimer(ITIMER_REAL / ITIMER_VIRTUAL) used by the app; signal.set_wakeup_fd and
  asyncio loops; Python-level signal handlers running while sampled.
- pthread_sigmask blocking SIGPROF in the main thread or in all threads under CTimer (silent loss, pending-signal
  pileup, crash when unblocked later?).
- errno preservation: does the signal handler clobber errno of the interrupted code (check by C ext / ctypes loop
  checking errno after a failing call while being sampled at high rate).
