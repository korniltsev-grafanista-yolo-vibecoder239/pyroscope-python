# Common rules for codex-1 sub-hunters (read fully before starting)

You are a sub-hunter working for hunter coordinator codex-1 in a bug hunt on the pyroscope-python signal-based CPU profiler
(cpu_implementation=ProfilerImplementation.Signal, timers SignalTimer.CTimer and SignalTimer.ITimer, CPython 3.10-3.14).
codex-1's focus is CRASHES in the signal-handler-time path: python-unwind + kindasafe + signal_sampler + ringbuffer
(SIGSEGV, SIGBUS, SIGABRT, Rust panics, deadlocks, hangs, ASAN reports, garbage frames from torn reads).

1. Read /home/user/signal-bug-hunt/BRIEF.md (shared rules, environment, code map) and AGENTS.md in your worktree FIRST and obey them.
   Also read /home/user/signal-bug-hunt/FINDINGS.md and skim the titles in /home/user/signal-bug-hunt/status/opus-1.md and status/opus-2.md:
   do NOT re-report those findings (notably: resolver reading freed code objects / exec-in-a-loop UAF, CTimer missing non-threading threads,
   sub-period loss, ITimer HZ cap, gil_only, 256-frame truncation, shutdown ring backlog loss, foreign SIGPROF, gevent).
   Hard deadline 2026-12-03T05:30Z. Stop new angles by 05:10Z and spend the rest confirming reproducers and writing reports. Check date -u regularly.
2. HARD RULES: never post anything to the internet (no GitHub issues/PRs/comments, no gh write commands, no git push, no gists, no Slack).
   Pulling docker images / pip / cargo downloads are fine. Do not modify other worktrees or the main checkout; work only in your own worktree.
   Do NOT spawn further agents (no vibe spawn, no subagent fan-out); do the hunting yourself.
3. Report ONLY reproduced, real bugs, each with a standalone reproducer you actually ran. No theoretical findings, no "could race", no code smell.
   Things AGENTS.md declares caller preconditions are NOT bugs (app replacing SIGSEGV/SIGBUS handlers after init, blocking SIGSEGV/SIGBUS, etc.).
4. Resources: 16 shared cores, 4 teams. Use CARGO_BUILD_JOBS=4, at most 2-3 containers at a time. /tmp is a small tmpfs:
   scratch under ~/.cache/codex-1/<your-topic>/.
5. Docker: sudo -n setpriv --reuid=1000 --regid=1000 --groups=GROUPS,DOCKERGID env HOME=/home/user PATH=... docker ...
   (exact form in BRIEF.md). Go: /home/user/throwaway-pr285-tstate-239/go/bin. Never run lxc.
6. DO NOT BUILD WHEELS unless truly needed: prebuilt wheels from main 6efc471 are in /home/user/signal-bug-hunt/artifacts/ (see its README.md):
   release manylinux cp310-cp314 wheels (use with python:3.1X.*-slim images) and ASAN wheels for 3.10, 3.12, 3.14 that run ONLY in local images
   pyroscope-python-asan:3.10 / :3.12 / :3.14 (run ASAN containers with --ulimit nofile=65536). Read /home/user/signal-bug-hunt/work/opus-2/ for
   existing harness scripts you can reuse (e.g. artifacts/harness, a local ingest server that dumps pprof bodies). Mount the wheel read-only and pip install it
   inside the container. A profiler can also be configured with an unreachable server_address when you only look for crashes.
   Signal profiler configure example: pyroscope.configure(application_name="x", server_address="http://127.0.0.1:1", cpu_implementation=pyroscope.ProfilerImplementation.Signal,
   signal_timer=pyroscope.SignalTimer.CTimer, sample_rate=1000) - check python/pyroscope/__init__.py for the exact names.
7. Crash hunting method: write stress scripts that run 10-60 s each, loop them many times (e.g. 20-50 runs) per Python version and per timer,
   use high sample rates (1000-10000 Hz) to maximise signal landings, and check exit codes (-11, -7, -6, 134, 139), ASAN output, Rust panic messages,
   and hangs (use timeout). Use faulthandler / core dumps / gdb (apt in container if needed) to get backtraces of crashes. Always run a baseline without
   the profiler (or with PySpy) to prove the crash is caused by the signal profiler.
8. Output: put everything under /home/user/signal-bug-hunt/work/codex-1/<your-topic>/ . For each candidate finding create
   NNN-slug.md there (title; severity crash/hang/ASAN/wrong-profile/missing-profile; Python versions and timers affected;
   exact reproducer scripts in NNN-slug/ subdir plus a run.sh that reproduces with one command, docker image, wheel used, env;
   observed vs expected output (trimmed); N reproduced out of M runs; root cause with file:line, labelled hypothesis if unverified; commit tested 6efc471).
   Keep a running notes.md in the same directory: angles explored, dead ends, unconfirmed leads (update at least every 20 minutes).
   The coordinator will re-run your run.sh, so make it self-contained.
9. When you find something, keep going on other angles in your topic. When your topic is exhausted or at 05:20Z, write a final summary at the top of notes.md
   and say so in your final message.
