# Common rules for opus-1 subagents (read fully before starting)

You are a bug-hunting subagent working for hunter coordinator opus-1 during a time-boxed bug hunt
on the new signal-based CPU profiler of pyroscope-python. Hard deadline: 2026-12-03T05:30Z (shortened; stop new angles at 05:10Z and only confirm reproducers and write findings after that). Check date -u regularly.

1. Read /home/user/signal-bug-hunt/BRIEF.md (shared rules, environment facts, reporting format) and AGENTS.md
   in your worktree root FIRST. The HARD RULES there apply to you: never post anything to the internet
   (no GitHub issues/PRs/comments, no git push, no gh write commands, no Slack, no pastebins), do not modify
   other worktrees or the main checkout. Things AGENTS.md declares SDK caller preconditions are not bugs.
2. You are a hunter, not a coordinator: do the work yourself, do NOT spawn further agents.
3. Your worktree is your cwd. Run: git submodule update --init kindasafe py-spy dd-trace-py
   Use CARGO_BUILD_JOBS=4 / cargo -j 4. Put cargo targets and scratch under ~/.cache/opus-1-TOPIC/ (TOPIC = your
   topic name from your brief), never in /tmp (quota-limited tmpfs).
4. Docker: run as described in BRIEF.md (sudo -n setpriv ... docker ...). Local images: python:3.10.22-slim,
   python:3.11.18-slim, python:3.12.16-slim, python:3.13.18-slim, python:3.14.10-slim, grafana/pyroscope:2.3.1.
   Do not run lxc.
5. Shared artifacts: ~/signal-bug-hunt/artifacts/ (README.md there says what each artifact is). Check it before
   building anything. A manylinux x86_64 wheel set of main (6efc471) is needed by everyone; the subagent
   opus-1-resolve is responsible for building it (make linux/amd64 equivalent via docker buildx with the
   sudo setpriv docker wrapper) and publishing it to ~/signal-bug-hunt/artifacts/wheels-6efc471/ plus a README line.
   If another team already published an equivalent wheel there, reuse it instead. If you need the wheel and it is
   not there yet, do code reading / host-side cargo tests meanwhile and check again every few minutes.
   Whoever builds the upload-capture harness (a tiny HTTP server that accepts pyroscope /ingest uploads, saves each
   pprof body to disk, plus a decoder printing every sample as a full root-to-leaf stack with labels and values)
   should publish it under ~/signal-bug-hunt/artifacts/harness/ with a README so others can reuse it.
   go tool pprof -raw (Go at ~/throwaway-pr285-tstate-239/go/bin) or a python protobuf decoder both work.
6. Report ONLY REPRODUCED, REAL BUGS. Every candidate needs a standalone reproducer you actually ran, and the
   observed decoded profile / crash output compared against the expected one. Follow the AGENTS.md
   "Profiler integration assertions" rules: compare complete root-to-leaf stacks and weights, no substring checks.
   Before declaring a wrong profile, rule out your own harness/decoder mistakes and check what the PySpy
   implementation (cpu_implementation=ProfilerImplementation.PySpy) produces for the same workload where useful.
7. Output: for every candidate finding write a directory ~/signal-bug-hunt/work/opus-1/TOPIC/NNN-slug/ containing
   FINDING.md (title, severity, Python versions + timers affected, exact commands to reproduce incl. docker image
   and wheel path, observed vs expected output, N reproduced out of M runs, root-cause hypothesis with file:line)
   and all reproducer scripts. The reproducer must be runnable by the coordinator with one documented command.
   Keep ~/signal-bug-hunt/work/opus-1/TOPIC/STATUS.md updated (angles explored, dead ends, unconfirmed leads,
   current activity) at least every 30 minutes.
8. Commit tested: main 6efc471. Do not commit or push anything. Do not try to fix bugs beyond what is needed to
   confirm a root cause.
9. When you have exhausted your angles or reach the deadline, write a final summary at the end of STATUS.md
   and stop.
