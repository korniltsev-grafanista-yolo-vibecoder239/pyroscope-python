# opus-2 envmatrix notes

## FINAL SUMMARY (2026-12-03 ~04:20Z, commit 6efc471) - topic exhausted

Candidate findings (reproducers with run.sh, re-run by me):
- 001-freed-code-misattributed (wrong-profile, 3.10-3.14, CTimer+ITimer, glibc+musl): CPU of module-level code (imports,
  exec'd code) is attributed to an unrelated function/file (often a function of the NEXT imported module) or line 0 in
  55-87% of its samples in a synthetic import loop, and 3.8%/11.9% of module-exec weight when re-importing real stdlib
  modules (3.12/3.14). Cause: deferred resolution of raw code-object addresses after the code object was freed and the
  address reused by another code object (only a type check guards reuse). PySpy baseline ~0%.
  Run: 001-freed-code-misattributed/run.sh (docker slim images, ~3 min).
- 002-ctimer-reinit-threads-unsampled (missing-profile, 3.10-3.13, CTimer): embedding app doing Py_FinalizeEx +
  Py_Initialize; in the second interpreter threading.Thread threads get 0 samples (thread hooks OnceLock not reset).
  3.14 second round crashes in import for any implementation (PyO3 re-init) - caveat in the report.
  Run: 002-ctimer-reinit-threads-unsampled/run.sh 3.12 (host, pbs python, ~30 s).

- 003-ctimer-sigpending-threads-unsampled (missing-profile, CTimer): threads whose timer_create fails under
  RLIMIT_SIGPENDING get no samples, only a log::warn, nothing in the profile. Run: 003-.../run.sh (~1 min, docker).
  (001 was merged by the coordinator into confirmed finding 004.)
- 004-signal-handler-stack-overflow-small-thread-stacks (crash, 3.10/3.12, both timers): near-full 64 KiB thread
  stacks survive normal signal handlers but SIGSEGV under Signal (~4 KiB extra handler stack). Run: 004-.../run.sh.
Round 2 angles (upload path, cgroup cpu limits, zipapp/frozen, large profiles) PASS or generic (see bottom).

Environment matrix, all PASS (complete stacks + counts within 1% for CTimer): musllinux wheel on python:3.10-3.14-alpine,
pbs musl 3.12/3.14, pbs glibc 3.10-3.14 (PIE and non-PIE, libpython linked into the exe), oldest patch releases
3.10.0/3.11.1/3.12.0/3.13.0/3.14.0, Ubuntu system 3.14.4, embedded launcher (single round), JIT, -X perf,
PYTHONMALLOC=debug, -X no_debug_ranges, -OO, faulthandler, PID 1, PyInstaller, subinterpreter code.
Clean refusals: 3.15 (configure False + logged reason, fallback works), 3.9 and free-threaded 3.13t/3.14t (not
installable, setup.py refuses source build with a clear message), import in subinterpreter (ImportError).
ITimer counts are ~60% of CPU on this host for any process (kernel; pure C check) - already reported by others.
Wheel built and shared: artifacts/pyroscope_io-1.4.0-cp310..cp315-musllinux_1_2_x86_64.whl.


Started 2026-12-03T03:32Z. Commit tested 6efc471.
Tools: tools/ingest.py (saves push bodies), tools/workload.py (main->a->b->spin_main, worker_entry->c->d->spin_worker,
records expected stacks + thread CPU), tools/pprofdec.py (pure python decoder), tools/check.py (full-stack compare).

## Angles / status
- musllinux wheel: building (docker/wheel-musllinux.Dockerfile + CARGO_BUILD_JOBS=4) -> artifacts/
- pbs (uv) pythons: host uv pythons have Py_ENABLE_SHARED=1 but executable does not link libpython.so (static-in-exe).
- pbs (uv) 3.10-3.14 gnu on host (3.10/3.11 PIE, 3.12-3.14 non-PIE executables with libpython linked into the exe,
  Py_ENABLE_SHARED=1 still): manylinux wheels from artifacts/, Signal+CTimer: PASS on all 5 (stacks exact incl. qualnames,
  counts within 1% of thread CPU * rate). ITimer: stacks exact, counts ~55-60% of expected -> host kernel artefact:
  plain C ITIMER_PROF test (~/.cache/opus-2/envmatrix/c/itimer.c) also delivers 230-265 of 400 signals. Not a bug.
- Signal profiles carry no thread_id/thread_name labels even with report_thread_id/name=True (known TODO in
  rust/src/signal_backend.rs "Apply thread tags once samples include the thread ID"); not reported as env finding.
- Free-threaded 3.14t: pip install from source refuses cleanly in setup.py (clear message, issue #163 link).
- musllinux wheel built (artifacts/, cp310-cp315). python:3.10..3.14-alpine (docker official, THREAD_STACK_SIZE 1M),
  Signal CTimer + ITimer: PASS all (stacks exact, CTimer counts within 1%). pbs musl 3.12/3.14 (dynamic musl, run in alpine): PASS.
  CTimer timer_create/timer_settime/gettid are raw syscalls (rust/crates/signal-timer/src/ctimer.rs), so no musl libc dependency.
- 3.15 (host uv 3.15.2, cp315 wheel built from source on host: ~/.cache/opus-2/envmatrix/wheel315): configure(Signal) returns
  False with logged "Signal: unwinding in the signal handler supports only Python 3.10 to 3.14, found 3.15" (only visible
  with enable_logging); process continues, shutdown() returns False, exit 0. Fallback configure(PySpy) afterwards works.
- 3.9 (python:3.9-slim): cp310 wheel "not a supported wheel"; source install fails at build requirements. Clean.
- free-threaded 3.14t: cp314 wheel "not a supported wheel on this platform"; source refused in setup.py. Clean.
- oldest patch releases via pbs: 3.10.0, 3.11.1, 3.12.0, 3.13.0, 3.14.0 with wheels built against latest patches: PASS both timers.
- Ubuntu system /usr/bin/python3.14 (3.14.4, --with-dtrace, libpython static in exe): PASS both timers.
- Debug builds (--with-pydebug): skipped. Header grep shows Py_DEBUG only changes recursion-limit macros and asserts in
  pycore_frame.h/pystate.h, not the struct fields the unwinder/resolver reads; since 3.8 debug is ABI compatible.
- ITimer undercount (~60% at 100 Hz) is host kernel behaviour (plain C too); already reported by load (001) and opus-1 weights (003).
- Subinterpreters (3.14 concurrent.interpreters, main thread runs interp.exec): both timers sample the subinterpreter
  frames (<module>;sub_outer;sub_spin), same as PySpy baseline. Occasional single [dropped: resolve_error] (honest marker).
  Unconfirmed lead: 1 ITimer sample of ~180 in 1 of 13 runs had <module> line 0 instead of 9 (not reproduced in 12 reruns).
- JIT (PYTHON_JIT=1, pbs 3.13/3.14 built with --enable-experimental-jit=yes-off), PYTHONPERFSUPPORT=1 (3.12/3.14),
  PYTHONMALLOC=debug (3.12/3.14): PASS (Signal CTimer, ITimer for JIT).
- FINDING 001-freed-code-misattributed (04:00Z): module-level code of imports / exec'd code is attributed to a
  function of the NEXT module (wrong name+file) or line 0 in 55-87% of its samples, all versions, both timers.
  Found via subinterpreter churn (tools/subchurn.py), then reduced to plain imports. PySpy baseline correct.
- Embedding (C launcher, libpython3.X.so from pbs, PIE launcher): single Py_Initialize round PASS (3.10/3.12/3.14).
  FINDING 002-ctimer-reinit-threads-unsampled (04:10Z): after Py_FinalizeEx + Py_Initialize, CTimer never samples
  threading threads (hooks not reinstalled, OnceLock INSTALLED). 3.10-3.13.
  Lead (not Signal specific, not reported as Signal finding): 3.14 second Py_Initialize round -> import pyroscope
  AttributeError on LineNo then segfault, also with default PySpy implementation (PyO3 re-init).
- Small thread stacks (threading.stack_size 64/128/256 KiB, C-level recursion to RecursionError, Signal 1000 Hz):
  3.14 no crash (175k RecursionErrors); 3.12/3.13 segfault even WITHOUT the profiler -> CPython, not ours. Dead end.
- -X no_debug_ranges (3.11-3.14) and -OO (3.14): PASS.
- RLIMIT_SIGPENDING (ulimit -i, per-user, shared with all processes of the uid): caller timer failure -> configure False
  with clear error; worker timer failure -> only a WARN log, the thread's samples are silently missing. Lead only.
- 001 strengthened with real stdlib re-imports (3.8% / 11.9% misattributed, PySpy ~0).
- PYTHONFAULTHANDLER=1 (3.12/3.14): profiles PASS; a real SIGSEGV after configure still prints faulthandler traceback.
- import pyroscope inside a 3.14 subinterpreter: clean ImportError ("does not support loading in subinterpreters"),
  main-interpreter profiler unaffected.
- Python as PID 1 in docker (python:3.12.16-slim, no init): PASS both timers.
- PyInstaller --onefile (pbs 3.12, pyinstaller from PyPI): PASS (stacks with PyInstaller-relative filenames).
- Lead: threads started with threading inside a subinterpreter use that interpreter's own threading module, so the
  CTimer hooks are not installed there (same family as opus-1 weights/001 unregistered threads); not separately tested.
- seccomp profile denying timer_create (docker --security-opt): CTimer configure False with clear EPERM message;
  ITimer works; in-process fallback CTimer(False) -> ITimer(True) profiles correctly.
- free-threaded 3.13t: wheel not installable, source build refused (same as 3.14t).
- musl kindasafe under real faults: python:3.14-alpine subinterpreter churn (SPIN 3 ms, N=400, 1000 Hz; interp close
  munmaps arenas): 3/3 runs exit 0, ~2.5 s [dropped: resolve_error] per run (recovered faults), plus 51-80 stack
  entries flagged by namecheck (MISPAIRED/BADLINE: same root cause as 001).
- 001 causal check: KEEP=1 (keep compiled code objects alive) -> 0.0% wrong on 3.10 and 3.14 (from 55.6% / 66.7%).

## Round 2 (coordinator angles, 04:15-04:35Z)
(1) resource limits
- FINDING 003-ctimer-sigpending-threads-unsampled: --ulimit sigpending=64, 200 threads, CTimer: 137 threads fail
  timer_create (EAGAIN, only log::warn), get 0 samples (8.9-10.5 s CPU missing), no [dropped] marker. 5/5 runs.
  ITimer same limit: threads sampled. Default limit (123800): all sampled.
- default limit, 2000 threads, CTimer: 0 timer_create failures, 96.0% of expected samples (GIL let 48 threads do almost all the work; the rest had ~0 CPU). PASS.
- --cpus=0.5 (50 threads): 93.5% of expected, all threads sampled; --cpuset-cpus=3: 96.8%. PASS (residual = short
  per-thread CPU truncation, opus-1 weights/002).
- --pids-limit=40 with the limit pre-exhausted by threads: configure() raises PanicException ("failed to spawn
  thread ... WouldBlock"; BaseException, not caught by `except Exception`) with 1-3 free slots, returns False with 0.
  SAME with the default PySpy implementation -> generic, not Signal-specific; lead only. No crash, no stray SIGPROF
  after the failed start (process keeps running 2.5 s), shutdown() False, exit 0, both timers.
(2) upload path (tools/ingest2.py, uprun.sh, upcheck.py; 1 thread, 20 s, upload_interval=2)
- baseline: 10 windows, 100% samples, no overlap/duplicates.
- server down first 7 s: the 3 windows sent while down are lost (no retry); PySpy identical -> generic.
- 500 / 429 for first 3 requests: those windows lost (no retry); PySpy identical -> generic.
- slow server 5 s / 15 s per response: uploads serialized, every window complete (no sampling stall, no loss of
  data that the server received), but shutdown() blocks until the backlog drains (process exit ~53 s / ~100 s for a
  20 s run); PySpy identical (52.9 s) -> generic session/upload behaviour.
- large profiles: 5000 and 40000 distinct functions (up to ~8000 distinct stacks per 2 s window, 1000 Hz):
  99.9% of samples, 0 wrong parents, uploads <= 21 KB gzip. PASS.
(3) zipapp/zipimport/frozen: python -m zipapp app.pyz on 3.10/3.12/3.14 slim: zip-imported stacks exact
  (/z/app.pyz/zmod.py names and lines), counts match CPU; frozen <frozen runpy>/<frozen posixpath> frames and lines
  consistent with PySpy. PASS.

## Round 3 (04:35-05:20Z): signal handler stack usage on small thread stacks
- FINDING 004-signal-handler-stack-overflow-small-thread-stacks (crash): 64 KiB threading thread doing json.dumps of a
  nested list at the deepest depth that survives ITIMER_PROF@5000 Hz with CPython's own handler and with a minimal
  counting C handler (1757-1860 deliveries, 0/5 crashes): Signal CTimer and ITimer crash 5/5 (SIGSEGV) on 3.10 and
  3.12. 3.14 is immune (stack-bound RecursionError). Band on 3.12: plain handler ok <= 580, Signal ok <= 540 -> ~3-4 KiB
  extra (4 KiB frame buffer in python_unwind::handler, no sigaltstack/SA_ONSTACK).
- Not finished: 3.11/3.13 and alpine/musl runs (3.13 run broke because run.sh was edited while it ran).
