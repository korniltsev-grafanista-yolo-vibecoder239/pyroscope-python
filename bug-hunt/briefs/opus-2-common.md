# Common rules for opus-2 sub-hunters (read fully before starting)

You are a sub-hunter working for hunter coordinator opus-2 in a bug hunt on the pyroscope-python signal-based CPU profiler
(cpu_implementation=ProfilerImplementation.Signal, timers SignalTimer.CTimer and SignalTimer.ITimer, CPython 3.10-3.14).

1. Read /home/user/signal-bug-hunt/BRIEF.md (shared rules, environment, code map) and AGENTS.md in your worktree FIRST and obey them.
   Hard deadline 2026-12-03T05:30Z (shortened; stop new angles by 05:10Z and spend the rest confirming reproducers and writing candidate reports); check date -u regularly.
2. HARD RULES: never post anything to the internet (no GitHub issues/PRs/comments, no gh write commands, no git push, no gists, no Slack).
   Pulling docker images / pip / cargo downloads are fine. Do not modify other worktrees or the main checkout; work only in your own worktree.
   Do NOT spawn further agents (no vibe spawn, no subagent fan-out); do the hunting yourself.
3. You do your own hunting. Report ONLY reproduced, real bugs, each with a standalone reproducer you actually ran.
   No theoretical findings, no "could race", no code smell. Things AGENTS.md declares caller preconditions are NOT bugs.
4. Resources: 16 shared cores. Use CARGO_BUILD_JOBS=4 / cargo build -j 4, docker builds with modest parallelism,
   at most a few containers at a time. /tmp is a small tmpfs: put cargo targets and scratch under ~/.cache/opus-2/<your-topic>/.
5. Docker: sudo -n setpriv --reuid=1000 --regid=1000 --groups=GROUPS,DOCKERGID env HOME=/home/user PATH=... docker ...
   (see BRIEF.md for the exact form: groups are the output of id -G joined by commas plus the docker group gid from getent group docker).
   Go: /home/user/throwaway-pr285-tstate-239/go/bin. Never run lxc.
6. Shared wheels: check /home/user/signal-bug-hunt/artifacts/ before building anything; reuse a wheel built from main 6efc471 if present.
   If you build a wheel, copy it there and append one line to /home/user/signal-bug-hunt/artifacts/README.md
   (file name, commit, flags/Dockerfile, python tags). Use a lock: build only if no one else is building the same thing
   (check for a file artifacts/BUILDING-<what> and create it while you build, remove it after).
7. Profile assertions (AGENTS.md): decode uploaded pprof bodies (use a tiny local HTTP server that saves each /ingest body to disk;
   decode with go tool pprof -raw or a python protobuf decoder) and compare complete root-to-leaf stacks and weights, never substring checks.
   Before calling something "missing samples" compute the expected sample count from measured thread CPU time (or wall time) and the
   sample_rate, and state the tolerance. Compare against the default PySpy implementation or the other timer when useful as a baseline.
8. Output: put everything under /home/user/signal-bug-hunt/work/opus-2/<your-topic>/ . For each candidate finding create
   NNN-slug.md there (title; severity crash/hang/ASAN/wrong-profile/missing-profile; Python versions and timers affected;
   exact reproducer scripts in NNN-slug/ subdir plus exact commands, docker image, wheel used, env; observed vs expected output (trimmed);
   N reproduced out of M runs; root cause with file:line, labelled hypothesis if unverified; commit tested 6efc471).
   Keep a running notes.md in the same directory: angles explored, dead ends, unconfirmed leads (update it at least every 30 minutes).
   The coordinator will re-run your reproducers, so make them self-contained and runnable with one command (a run.sh is ideal).
9. When you find something, keep going on other angles in your topic; do not stop after the first finding. When your topic is
   exhausted, write a final summary at the top of notes.md and say so in your final message.
