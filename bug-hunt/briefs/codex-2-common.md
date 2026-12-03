# Common rules for codex-2 subagents (read fully before starting)

You are a bug-hunting subagent working for hunter coordinator codex-2 during a time-boxed bug hunt on the new
signal-based CPU profiler of pyroscope-python (cpu_implementation=ProfilerImplementation.Signal, timers
SignalTimer.CTimer and SignalTimer.ITimer, CPython 3.10-3.14). Hard deadline: 2026-12-03T05:30Z. Stop new angles
at 05:10Z; after that only confirm reproducers and write findings. Check date -u regularly. You have ~60 minutes,
so prefer fast docker-based experiments with the prebuilt wheels over building anything.

1. Read /home/user/signal-bug-hunt/BRIEF.md (shared rules, environment, reporting) and AGENTS.md in your worktree
   root FIRST. HARD RULES: never post anything to the internet (no GitHub issues/PRs/comments, no git push, no gh
   write commands, no Slack, no pastebins); do not modify other worktrees or the main checkout. Things AGENTS.md
   declares SDK caller preconditions are not bugs (replacing SIGSEGV/SIGBUS handlers after init, blocking
   SIGSEGV/SIGBUS, etc).
2. You are a hunter, not a coordinator: do the work yourself, do NOT spawn further agents.
3. Your worktree is your cwd (for code reading). If you need submodules: git submodule update --init kindasafe py-spy dd-trace-py.
   Use CARGO_BUILD_JOBS=4. Scratch and cargo targets go under ~/.cache/codex-2-TOPIC/, never /tmp.
4. Docker: see BRIEF.md (sudo -n setpriv ... docker ...). Prebuilt release wheels of main 6efc471 for cp310-cp314:
   ~/signal-bug-hunt/artifacts/wheels-6efc471/ (manylinux) and ASAN wheels in artifacts/asan-3.10, asan-3.12, asan-3.14
   (run only in local images pyroscope-python-asan:3.X, use --ulimit nofile=65536). Upload-capture harness with
   decoder: ~/signal-bug-hunt/artifacts/harness/ (read its README.md; run.sh PYVER OUTDIR SCRIPT). Do not rebuild wheels.
5. ALREADY KNOWN, DO NOT RE-REPORT (read /home/user/signal-bug-hunt/FINDINGS.md and skim the titles in
   ~/signal-bug-hunt/findings/*/ too): CTimer misses threads not created by threading.Thread; CTimer loses sub-period
   remainder per thread; threads starting during configure() never armed; ITimer undercount above HZ; gil_only ignored;
   thread tags ignored; embedded Py_FinalizeEx+Py_Initialize hooks not reinstalled; shutdown() discards undrained ring
   samples; foreign SIGPROF (app setitimer) counted as samples / SIGPROF handler installed after configure empties the
   profile; ITimer charges SIGPROF-blocking threads CPU to an idle thread; RLIMIT_SIGPENDING timer_create failure;
   resolver reading freed code objects; 3.14 subinterpreter resolve_error; deep stacks >256 frames; 3.10 _bootstrap_inner
   SDK frame; 3.13 __init__ shim frame; short bursts skid to sleep line.
6. Report ONLY REPRODUCED, REAL BUGS with a standalone reproducer you actually ran. Profile assertions follow AGENTS.md
   "Profiler integration assertions": compare complete root-to-leaf stacks and weights, no substring checks. Rule out
   harness mistakes; compare with ProfilerImplementation.PySpy where useful (a behaviour PySpy shares is usually not a
   Signal bug). Crashes, hangs, deadlocks, ASAN reports, and silently-missing profiles are the most valuable.
7. Output: for every candidate finding write ~/signal-bug-hunt/work/codex-2/TOPIC/NNN-slug/FINDING.md (title, severity,
   Python versions + timers affected, exact one-command reproduction incl. docker image and wheel path, observed vs
   expected, N reproduced out of M runs, root-cause hypothesis with file:line labeled as hypothesis if unverified)
   plus all reproducer scripts in that directory. Keep ~/signal-bug-hunt/work/codex-2/TOPIC/STATUS.md updated
   (angles explored, dead ends, unconfirmed leads, current activity) every ~20 minutes.
8. Commit tested: main 6efc471. Do not commit or push. Do not fix bugs beyond confirming a root cause.
9. When you exhaust your angles or reach the deadline, write a final summary at the end of STATUS.md and stop.
