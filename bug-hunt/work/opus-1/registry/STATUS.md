# opus-1-registry STATUS (final, 2026-12-03 ~04:55Z)

## Findings (both reproduced, FINDING.md + one-command repro.sh in each dir)
- 001 CTimer never samples threading.Thread threads started inside a subinterpreter: their own threading module is never
  hooked, so register_thread is never called. 3.12/3.13/3.14, 9/9 CTimer runs 0 weight for ~1 s CPU; ITimer sees complete
  stacks. -> registry/001-subinterp-threads-unregistered/repro.sh 3.14 3
- 002 CTimer deletes a thread's timer in Thread._delete (3.11+) / after _bootstrap_inner (3.10), but the thread then still
  runs Python code in PyThreadState_Clear (threading.local finalizers): that CPU is lost. 3.10/3.12/3.14, 9/9 runs 0 weight
  for ~1 s CPU; ITimer and PySpy see Conn.__del__;w_tls_del;burn. -> registry/002-thread-exit-cleanup-cpu-unsampled/repro.sh 3.12 3

## Explored, no bug (scripts in 000-scan/: reg.py, stress.py, daemon_exit.py; CTimer weight/CPU 0.97-1.00 for every worker)
- run() raising, SystemExit in thread, Thread subclass overriding start()/run(), threading.Timer, ThreadPoolExecutor warmed
  before configure and reused in session 1 and again after shutdown()+configure(), asyncio.to_thread, loop.run_in_executor (3.10/3.12/3.14)
- threads started before configure / during session 1 that burn only in session 2 (after shutdown + configure)
- threading.settrace hook calling current_thread(): no double/dummy registration (settrace has no c_call events; the setprofile
  variant was reasoned through: it can create a _DummyThread at exit, but unregister still runs after it, self-healing)
- stress: 60 configure/shutdown cycles, 3 threads churning short-lived threads, 8 burners started at random cycles: all armed in
  the final session (2 runs x 3.10/3.12/3.14). Rust LIVE/TIMER lock ordering reviewed (register/unregister/attach/detach), no
  lost-update window found.
- daemon thread burning while main exits without shutdown(): the atexit final upload has its CPU (ratio 0.99-1.00, 3.10/3.12/3.14)
- 3.14 InterpreterPoolExecutor worker threads: armed, weight 0.99 of CPU (only 011-style resolve_error and missing
  main-interpreter caller frames, already opus-1/011)

## Not covered / left out
- 3.10/3.11 subinterpreter threads (private API refuses threads in isolated subinterpreters; _testcapi route not tried)
- fork-related registry issues: left to codex-2 (their 001/005 cover them)
