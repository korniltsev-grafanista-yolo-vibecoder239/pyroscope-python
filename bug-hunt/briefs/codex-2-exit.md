# codex-2 sub-hunt: lifecycle / exit (TOPIC=exit)

Read ~/signal-bug-hunt/briefs/codex-2-common.md first and follow it.

Focus: configure / shutdown / restart / interpreter exit for the Signal profiler, CPython 3.10-3.14, CTimer and ITimer.
Angles:
- Many configure/shutdown cycles (100+) in one process with busy threads alive across cycles: crashes, hangs, leaking
  timers, fds, threads or memory, profile empty or wrong after N restarts, threads created in earlier sessions not
  sampled in later sessions (pre-existing threads), timer switch CTimer->ITimer->CTimer between sessions.
- configure() called twice without shutdown; configure()/shutdown() from a non-main thread; shutdown() racing with
  threads starting/exiting; shutdown while a thread is in a long C call.
- Interpreter exit without shutdown(): daemon threads still running Python code at finalization while SIGPROF fires
  (crash / hang / ASAN during Py_FinalizeEx), sys.exit from main with busy daemon threads, os._exit, atexit handlers
  that run CPU work (are they profiled/uploaded?), exceptions at exit, KeyboardInterrupt. Loop exit scenarios many
  times (crashes at exit are often rare: run 200+ iterations, check exit codes and stderr).
- Use the ASAN wheels (artifacts/asan-3.10/3.12/3.14) for the exit/finalization races.
