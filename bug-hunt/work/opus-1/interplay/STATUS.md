# opus-1-interplay STATUS (updated 04:12Z)
Workloads: ~/.cache/opus-1-interplay/w, outputs ~/.cache/opus-1-interplay/o. NOTE harness run.sh does not pass custom env; use EXTRA_DOCKER_ARGS=-e X=..
Explored, clean (signal profile matches ground truth; complete stacks, no mixing):
- raw greenlet two CPU-burning greenlets switching (N=20000 and N=50 per switch), 3.10-3.14 ctimer+itimer
- gevent 3 greenlets with gevent.sleep(0), 3.10/3.12/3.13/3.14 (signal clean; PySpy shows mixed stacks itself)
- sys.settrace python tracer, sys.setprofile, sys.monitoring LINE callback (3.12-3.14), LineNo first/none: correct leaf/lines
- PYTHONPERFSUPPORT=1 (3.12-3.14), PYTHONDEVMODE=1 (3.10, 3.14): clean
Current: frame manipulation (f_lineno jump, generators across threads, frame.clear, held frames)
- 04:15Z FINDING 001-foreign-sigprof-inflates-or-kills-profile (CTimer counts app ITIMER_PROF SIGPROF -> 8x weight; handler installed after configure -> empty profile)
- odd/garbage co_linetable via code.replace (empty/random/ff/trunc/huge firstlineno): no crash, line 0 fallback (resolve team covers lines)
- generated code with firstlineno 100000 and 300-line gaps: correct 3.10-3.14
- 04:21Z FINDING 002-gevent-green-thread-exit-stops-ctimer (monkey.patch_all + one green Thread exit -> main thread CTimer removed, all later CPU lost, 3.10-3.14)
- clean: coverage.py CTracer (3.10, 3.13) and sysmon core (3.12, 3.14); generators resumed on other threads; ctypes qsort/re.sub/sorted key/reduce callbacks (3.10-3.14); greenlet N=1 switching at 250 Hz (3.10-3.14)
- 04:30Z FINDING 003-sigprof-masked-thread-cpu-lost-or-misattributed (thread blocking SIGPROF: CTimer 0 samples; ITimer attributes its CPU to main thread's join stack)
- clean: f_lineno jump under settrace (3.10/3.12/3.14); greenlet create/kill stress 4 threads x 1000 Hz (3.11/3.12/3.14): ~10% empty stacks also in PySpy (greenlet C code without frames) -> not a bug
- lead (not reported, too rare): ~1 per 20000 samples [dropped: invalid_code_type] / [dropped: read_errors] on 3.12 at 1000 Hz, with and without greenlet (ctl1.py 4 threads: 2 read_errors). 3.13 none seen.
- 003 overlaps findings/opus-1/013 (ITimer half); CTimer half is new
- 04:34Z 001 addendum: ITimer stops silently on app setitimer(ITIMER_PROF,0); 002 addendum: sampling resumes only at next green-thread start (gev3.py)
- 04:37Z 001 addendum: reproduced with real vmprof 0.6.0 (3.10, 3.12): 7x inflation or empty profile depending on order
- 04:38Z clean: uvloop 0.23 (Cython loop) tasks + call_soon callbacks (3.12, 3.14; PySpy itself shows broken stacks); sys.monitoring INSTRUCTION+JUMP local events (3.12-3.14); PYTHON_PERF_JIT_SUPPORT=1 (3.13, 3.14); PYTHONPROFILEIMPORTTIME=1 (3.12); PYTHONFAULTHANDLER=1 + huge freed code objects (3.10-3.14, no drops/crash)
- dead end: _DummyThread timers for finished foreign threads do not leak in practice (pthread ident reuse replaces entries; 2000 foreign threads -> 3-4 timers)
- 04:37Z 004 (dup-instance of opus-1/001): gevent threadpool CPU never sampled under CTimer
- 04:38Z dead ends: thread churn 1500 short threads at 1000 Hz (3.11-3.14): no read_errors/invalid_code_type (ITimer no_thread_state 3-5% likely covered by other teams); register/unregister/attach lock order (no ABBA)
- NOTE for coordinator: findings 001 and 002 got addenda after promotion to findings/opus-1/015 and 016 (vmprof real-world repro, ITimer disarm, gev3 re-arm behaviour, eventlet).

## FINAL SUMMARY (04:38Z)
Reproduced findings (all in ~/signal-bug-hunt/work/opus-1/interplay/):
1. 001-foreign-sigprof-inflates-or-kills-profile: SIGPROF from any other source (app/other profiler setitimer(ITIMER_PROF), e.g. vmprof)
   is recorded as full-period CTimer samples -> 7-8x CPU inflation (3.10-3.14); SIGPROF handler installed after configure
   -> silently empty profile; ITimer stops silently when the app disarms ITIMER_PROF. Real-world repro with vmprof 0.6.0.
2. 002-gevent-green-thread-exit-stops-ctimer: with gevent (and eventlet) monkey patching, the exit of any green threading.Thread
   unregisters the shared OS tid and deletes the main thread's CTimer; all CPU until the next green-thread start is lost
   (3.10-3.14, no warning). ITimer and PySpy fine.
3. 003-sigprof-masked-thread-cpu-lost-or-misattributed: thread blocking SIGPROF via pthread_sigmask -> CTimer never samples it;
   ITimer attributes its CPU to the main thread's join() stack. ITimer half overlaps findings/opus-1/013.
4. 004-gevent-threadpool-cpu-never-sampled-ctimer: real-world instance of findings/opus-1/001 (gevent threadpool workers not
   started via threading.Thread -> never sampled under CTimer). Marked duplicate.
Clean angles (signal profile matched ground truth and/or PySpy): greenlet raw switching (incl. 1-op switch, 1000 Hz, threads,
greenlet kill), gevent hub/Cython, uvloop, eventlet, sys.settrace/setprofile, sys.monitoring LINE/INSTRUCTION/JUMP, coverage.py
CTracer + sysmon, f_lineno jumps, generators across threads, ctypes/re/sorted/reduce callbacks, -X perf / perf_jit / dev /
importtime / faulthandler, generated code with huge line numbers, garbage co_linetable via code.replace (no crash, line 0).
Unconfirmed lead: ~1 per 20000 samples [dropped: invalid_code_type]/[dropped: read_errors] on 3.12 at 1000 Hz with 4 threads
(with and without greenlet); not reproducible enough to report.
- 04:39Z coordinator follow-up (shared ident/native_id without gevent): eventlet already in 002. NEW 005-stale-dummythread-ident-reuse-foreign-thread-unsampled
  (3.10-3.12: second foreign thread reusing the pthread ident gets the stale _DummyThread -> never sampled; 3.13/3.14 fine; related to opus-1/001)
- 04:47Z 002 addendum: realistic trigger confirmed, ThreadPoolExecutor under gevent (3.12, 3.14): all CPU after executor shutdown lost (gev4.py)
- 04:47Z clean: exceptions through 5 frames with kept tracebacks + held sys._getframe() of generator (3.10-3.14). The 3.12-only weight
  on the except line also shows in PySpy, so it is CPython behaviour. Subinterpreter tstate swap is covered by opus-1/011.
- 04:45Z clean / not new: subinterpreter run on the same OS thread on 3.12 (_xxsubinterpreters.run_string) and 3.13 (_interpreters.exec).
  Signal attributes the 2 s correctly to <module> (<string>:10) ; sub_burn as its own root, without caller frames (as noted in 011);
  PySpy misses the subinterpreter CPU entirely. No resolve_error drops on 3.12/3.13 in this shape (011 is 3.14).
- Not tested (coordinator list): Thread subclasses overriding run/start. Overriding run does not touch the hooks; a start that
  calls super().start() takes the normal _bootstrap_inner path. No shared ident/native_id case found without gevent/eventlet.

## FINAL SUMMARY UPDATE (04:45Z)
Findings: 001 (filed as opus-1/015), 002 (filed as opus-1/016, addenda: eventlet, gev3 re-arm, gev4 ThreadPoolExecutor trigger),
003 (dup of opus-1/013, attached), 004 (dup instance of opus-1/001), 005 NEW stale _DummyThread ident reuse (3.10-3.12).
Stopping new angles.
