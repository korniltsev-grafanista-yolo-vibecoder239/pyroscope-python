# codex-2 / fork sub-hunt status (updated 04:54Z; second angle: CTimer thread-hook robustness)

Intended behaviour: forking while pyroscope runs triggers a DeprecationWarning ("unsupported") in the parent, but the
after_in_child hook (rust/src/lib.rs:48) leaks the agent and resets state so the child can configure() again, and
scripts/tests/test_fork_warning.py:38 asserts exactly that. shutdown()-before-fork + configure() in the child is the
documented, integration-tested path (signal_lifecycle_workload.py:31, configure from the forking thread only).

## Findings (all reproduced, details + reproducers in NNN-*/FINDING.md)
- 001 [missing-profile] Fork child of a running Signal parent cannot configure(): "failed to install the signal handler:
  entity already exists" (HANDLED_SIGNALS / leaked session not reset in the child, TODO at rust/src/lib.rs:49). Child
  profile 100% missing, silently (configure returns None). 3.10-3.14, CTimer+ITimer; PySpy fine. Also via
  ProcessPoolExecutor with fork (Linux default 3.10-3.13). Side effect: the leaked CTimer (threads::TIMER) still arms every
  thread the child creates; a child that never uses pyroscope gets SIGPROF (its own SIGPROF handler ran 49x in 0.5 s);
  shutdown() in the child does not stop it.
- 002 [missing-profile] CTimer 3.10-3.12: configure() from a non-main thread in a fork child (also on the supported
  shutdown-before-fork path) registers the main thread with the parent's stale Thread.native_id (_register_stack_threads,
  python/pyroscope/__init__.py:242) -> timer_create EINVAL -> main thread never sampled (0 of 1.0 s). 3.13/3.14, ITimer,
  PySpy unaffected.
- 003 [ASAN] Fork child of a running CTimer parent exiting via sys.exit with daemon threads: the leaked timers keep firing
  through Py_FinalizeEx and the SIGPROF handler (python_unwind::unwind_thread) reads a PyThreadState freed by
  _PyThreadState_DeleteExcept (heap-use-after-free). 3.10, 3.12 (2-8 of 40 children). No-fork control clean in the handler
  (at_exit drop_agent stops timers); its only reports are the known resolver F1.
- 004 [missing-profile] CTimer 3.10-3.14: if threading.Thread was replaced by a subclass before configure(), the hooks are
  installed only on that subclass (python/pyroscope/__init__.py:203); threading.Timer and threads built from the original
  class are never sampled (0 of 0.8 s; ITimer and PySpy ~1/3 each). Distinct from F2 (these are real threading.Thread objects).

## Thread-hook angle, no bug (hooks/hooks.py, SCEN=..., 3.10 + 3.12 + 3.14, Signal CTimer vs PySpy)
- settrace / setprofile before configure (tracer frame `tr` visible in ~9% on 3.12 = real tracer CPU), thread started before
  pyroscope import, run() raising then another thread, ThreadPoolExecutor workers reused across shutdown/configure,
  thread started from atexit, thread started from a __del__ finalizer during gc, Thread.start/run wrapped after configure:
  complete stacks and weights match PySpy (3.10 extra _bootstrap_inner frame = known).

## Explored, no bug (scripts in explored/)
- shutdown-before-fork then configure in parent+child, incl. fork from a non-main thread with live parent threads,
  3.10-3.14 CTimer+ITimer: correct complete stacks and weights (ITimer undercount = known F5; 3.10 _bootstrap_inner frame known).
- 200 forks at 1000 Hz with 8 busy threads; child modes exit/work/thread/configure/shutdown with os._exit and sys.exit
  (3.12 CTimer+ITimer): no crash/hang, parent keeps sampling correctly.
- ProcessPoolExecutor spawn/forkserver with worker configure (3.12, 3.14): worker profiles correct.
- 150 subprocess spawns (preexec_fn / Popen / posix_spawn) at 1000 Hz, 3.12 CTimer+ITimer: no hang/failure.
- ASAN 3.12/3.14 CTimer+ITimer: 30 forks of a running parent with child threads sampled by the leaked timer, joined
  before os._exit: clean. ASAN 3.10/3.14 supported path x5: clean.

## Unconfirmed leads / notes
- shutdown() leaves SIGPROF at SIG_IGN, inherited by exec-ed children (deliberate, signal-timer lib.rs:25; also noted by codex-2-exit).
- 001 side effect: blocking calls in a fork child may see EINTR from the leaked CTimer signals (not tested).
- 003 on 3.14: 0/40 in one run (3.14 hangs daemon threads at finalization instead of freeing their tstate - unverified).
- Raw ctypes/C fork without Python hooks (uWSGI without --py-call-uwsgi-fork-hooks) while running: not explored (explicitly unsupported).

## Final summary (written 04:56Z, closed on coordinator stop request; no runs after 04:55Z)
Four reproduced findings: 001 (fork child cannot configure Signal, plus leaked CTimer SIGPROF in children), 002 (3.10-3.12
CTimer fork child configured from a non-main thread never samples the main thread), 003 (ASAN UAF of a freed PyThreadState in
the SIGPROF handler in fork children at exit), 004 (CTimer hooks installed on a replacement threading.Thread subclass miss
threading.Timer and original-class threads). 004 control: the same replacement after configure() passes.
Thread-hook scenarios other than 004 match PySpy on 3.10/3.12/3.14. Not covered: 3.11/3.13 for the non-004 hook scenarios,
subclasses overriding private hooks (_delete/_set_native_id/_bootstrap_inner without super), real monkeypatching libraries
(gevent/eventlet/APM agents; no network to install them).
