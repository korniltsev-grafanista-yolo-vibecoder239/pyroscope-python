# opus-2 status: FINAL (2026-12-03T05:24Z; deadline 05:30Z)

Focus: missing profiles, cross-version / environment edge cases. Commit tested: main 6efc471.
Subagents (claude opus-5-5): opus-2-load (eaf19899), opus-2-envmatrix (5559fed7), opus-2-asan (3d726f7c). All finished / killed at the deadline.
Work dirs with raw notes: ~/signal-bug-hunt/work/opus-2/{load,envmatrix,asan}/notes.md

Confirmed findings in ~/signal-bug-hunt/findings/opus-2/. Each one was re-run by opus-2, on at least one Python version or variant the sub-hunter had not tested:
- 001 ITimer under-reports CPU and is capped at the kernel HZ: at 10 kHz it reports 6% of true CPU, with no marker (wrong-profile)
- 002 CTimer never samples threads not created by threading.Thread (_thread, C/ctypes threads). On 3.10-3.12 a second foreign thread that reuses the ident is also never sampled (missing-profile)
- 003 CTimer drops each thread's sub-period remainder: short-lived threads (3-8 ms of CPU) get zero samples (missing-profile)
- 004 the deferred resolver reads freed code objects: ASAN heap-use-after-free, and release builds misattribute 55-87% of CPU in short-lived code (imports, exec) to the wrong function/file (wrong-profile + ASAN; borderline with the documented "no object identity" limitation)
- 005 Signal silently ignores gil_only=True (wrong-profile, low)
- 006 CTimer after Py_FinalizeEx + Py_Initialize (embedding): thread hooks are not reinstalled and threading threads get 0 samples while configure() returns True (missing-profile, low, edge case)
- 007 shutdown() silently discards undrained ring records: the last <=10 ms of every session (20 ms sessions report 46% of CPU), and under GIL-free load ~15% of CPU (missing-profile)
- 008 CTimer: each thread holds one RLIMIT_SIGPENDING slot. Once the limit is exhausted, threads are never sampled (only a log::warn, no drop marker) and the app's own RT signals fail with EAGAIN (missing-profile, env-dependent)
- 009 Python 3.10 + CTimer: threads already running at configure() are never unregistered, so a later thread that reuses the tid gets 0 samples (missing-profile, 3.10 only). Side note: on 3.10 the profiler's own _bootstrap_inner wrapper appears as an extra frame in every thread stack
- 010 a thread blocking SIGPROF (pthread_sigmask, SIGPROF only): ITimer charges its CPU to another, idle thread's stack, and CTimer drops it silently (wrong-profile / missing-profile)
- 011 the Signal SIGPROF handler needs ~4 KiB more stack (no sigaltstack, 4 KiB frame buffer). Threads near their stack limit (64 KiB thread stack, deep json recursion) SIGSEGV 3/3 where the no-profiler and CPython-handler controls pass (crash; 3.10/3.12, not 3.14)

Reproduced but judged by-design, not filed: a qualname > 4096 chars drops the whole stack as [dropped: resolve_error] (intentional, visible marker); stacks > 256 frames go to [dropped: truncated]; oncpu=False is refused for Signal.

Baselines that pass:
- ASAN integration suite -profiler=signal: 3.14 (x1 plus -count=5 Signal|Callbacks) ALL PASS; 3.12 -count=2 ALL PASS; 3.10 -count=2 35 PASS, 1 timeout in CTimerOverruns at host load ~61 (reruns pass, load-sensitive 60 s test timeout, not a hang)
- ASAN stress on 3.10/3.12/3.13/3.14 at 1 kHz and 10 kHz: clean except the 004 code churn
- musllinux wheel on alpine 3.10-3.14, both timers: PASS
- python-build-standalone static-in-exe 3.10-3.14, oldest patch releases, and Ubuntu system 3.14: PASS
- 3.9, 3.15 and free-threaded 3.14t refuse cleanly (wheel not installable / configure returns False with a logged error)
- subinterpreters 3.14 sample correctly; zipimport/frozen names correct
- --cpus=0.5 and single-core cpuset fine; 40k distinct functions per window fine; window continuity fine
- high sample rates with CTimer accurate (overruns counted); threads started before configure sampled

Generic (same with PySpy), not filed:
- server down or 500/429 loses windows (no retry)
- a slow server blocks shutdown() until the backlog drains
- with --pids-limit exhausted, configure() raises PanicException (a BaseException)

Not covered: arm64 under qemu (a wheel build under emulation does not fit the shortened 2 h window); debug (--with-pydebug) builds (ABI argument only).

Unconfirmed leads:
- samples with an empty stack (zero frames) are uploaded as-is for CPU in threads that have a tstate but no frame (thread bootstrap/teardown, subinterpreter create/close), up to ~10% in churn workloads; py-spy skips these
- 1 ITimer sample with <module> line 0 in 1 of 13 subinterpreter runs (not reproduced in 12 reruns)
- the ITimer loss below HZ (~30-40% at 100 Hz) also shows with plain C setitimer on this VMware guest: host-specific
