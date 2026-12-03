# Signal profiler bug hunt (brief for hunter coordinators)

Started 2026-12-03T03:30Z. Hard deadline: 2026-12-03T05:30Z (2 hours; shortened from 6 by the user). Check `date -u` regularly.
Global coordinator: a separate Claude session (4108ad79) that deduplicates findings across hunters.

## Goal

Find real bugs in the new signal-based CPU profiler of pyroscope-python
(`cpu_implementation=ProfilerImplementation.Signal`, timers `SignalTimer.CTimer` and `SignalTimer.ITimer`,
CPython 3.10-3.14): crashes (SIGSEGV, SIGBUS, SIGABRT, panics, deadlocks, hangs, ASAN reports),
incorrect profiles (wrong frames, wrong function names / file names / line numbers, wrong stack order,
wrong sample weights, samples attributed to the wrong thread, garbage strings), and missing profiles
(samples lost, threads never sampled, empty uploads, profiler silently stops after restart/fork/etc).

REPORT ONLY REPRODUCED, REAL BUGS. A finding needs a standalone reproducer that you actually ran and
that demonstrates the failure (crash output, ASAN report, or a decoded profile compared against the expected
one). No theoretical findings, no "could race", no code-smell reports. If you cannot reproduce it, it does not go
in the findings directory (you may keep a short "unconfirmed leads" list in your status file).

## Code map (repo root = your worktree)

- `rust/src/signal_backend.rs`, `rust/src/signal_sampler.rs`, `rust/src/signal_sampler/tests/` - backend, signal handler side, deferred resolution
- `rust/crates/python-unwind` - async-signal unwinder (reads CPython frames via kindasafe)
- `rust/crates/python-resolve` - deferred name/line resolution (strings, co_lines/linetable for 3.10 and 3.11+)
- `rust/crates/python-offsets` - per-version struct offsets
- `rust/crates/ringbuffer` - signal handler -> resolver ring buffer
- `rust/crates/signal-timer` - CTimer (timer_create per thread) and ITimer
- `rust/crates/pprof` - incremental pprof builder
- `kindasafe/` submodule - fault-recovering memory reads (SIGSEGV/SIGBUS handlers)
- `rust/src/pyroscope.rs`, `rust/src/lib.rs`, `rust/src/session.rs`, `python/pyroscope/__init__.py` - API, lifecycle, upload
- `integration-test/` (Go, docker based, `-profiler=signal`), `scripts/tests/`, `docker/asan.Dockerfile`, `asan.md`, `README.md`, `stack.md`
- Recent commits: 675a193, f6a0e3e, 3370108, 6efc471 (git log / git show them).

READ `AGENTS.md` FIRST. Its "Fault recovery signal handlers" section defines the SDK contract. Things it declares
caller preconditions are NOT bugs: an app replacing SIGSEGV/SIGBUS handlers after init, blocking SIGSEGV/SIGBUS
during the walk or on the resolver thread, etc. Do not report those. Also do not report "use syscalls instead of
kindasafe reads" style design changes.

## Environment facts (this host)

- 16 cores, 30 GB RAM, shared by 4 hunter teams. Keep at most 3 concurrently running subagents per hunter team,
  and use `cargo build -j 4` / `CARGO_BUILD_JOBS=4`.
- Fresh worktrees have no submodules: `git submodule update --init kindasafe py-spy dd-trace-py`.
- `/tmp` is a quota-limited tmpfs: put cargo targets and big scratch under `~/.cache/<your-name>/`.
- Docker: account is not in the docker group; run as `sudo -n setpriv --reuid=1000 --regid=1000 --groups=$(id -G | tr ' ' ','),$(getent group docker | cut -d: -f3) env HOME=$HOME PATH=$PATH docker ...`.
  Local images exist: python:3.10.22-slim, python:3.11.18-slim, python:3.12.16-slim, python:3.13.18-slim, python:3.14.10-slim, grafana/pyroscope:2.3.1.
- Building a wheel: see `Makefile` (`linux/amd64` target, `docker/wheel.Dockerfile`) and ASAN wheel (`make asan/wheel`, `make asan/image`, `asan.md`).
  Building docker images in parallel is heavy; prefer reusing a built wheel. Put shared built artifacts (wheels) under `~/signal-bug-hunt/artifacts/` with a README line saying what commit/flags they were built from, so other teams can reuse them.
- Go toolchain: `~/throwaway-pr285-tstate-239/go/bin` (not on PATH).
- Host CPython 3.15 from uv: `~/.local/bin/python3.15` (signal profiler does not support 3.15; use docker images for 3.10-3.14).
- Never run `lxc` (installer stub).
- A pyroscope server for receiving profiles: `grafana/pyroscope:2.3.1` image; or point `server_address` at a tiny local HTTP server that dumps the uploaded pprof bodies to disk and decode them (e.g. with `go tool pprof -raw` or a protobuf decoder).
- Profile assertions: follow AGENTS.md "Profiler integration assertions" - compare complete root-to-leaf stacks and their weights, never substring checks.

## HARD RULES

- Do NOT post anything to the internet: no GitHub issues, PRs, comments, gists, pushes, Slack, pastebins, nothing. No `git push`. No `gh` write commands.
- Do not modify the other worktrees or the main checkout. Work only in your own worktree and in worktrees you create for your subagents.
- You are a COORDINATOR. Do not do the hunting yourself. Split your focus area into concrete sub-hunts and spawn subagents
  (see below), wait for their results, verify their reproducers yourself by re-running them, then spawn new subagents on
  new angles. Keep going until the deadline; when a subagent finishes, start another one on an unexplored angle.
- Subagents get the same hard rules (copy this file's path into their prompt and tell them to read it).

## How to spawn subagents

Create one worktree per subagent so builds do not clash, then spawn into it:

    vibe wt add pyroscope-python tw/hunt-<you>-<topic> --base main
    vibe spawn --agent <AGENT> --model <MODEL> [--context-size <SIZE>] --cwd <worktree path printed above> -n <you>-<topic> "PROMPT"

Codex hunters spawn: `--agent codex --model gpt-6-astra --context-size 872k --daybreak-blue` (Daybreak Blue is required; without it Codex turns are refused).
Claude hunters spawn: `--agent claude --model claude-opus-5-5`.
PROMPT goes through bash: no backticks and no dollar-paren in it. Write each sub-brief to a file
(e.g. `~/signal-bug-hunt/briefs/<you>-<topic>.md`, using a heredoc with a quoted delimiter) and make the prompt a plain sentence pointing at it.
Track subagents with `vibe ls`, read their output with `vibe logs <id>`, nudge with `vibe send <id> "..."`.
Kill finished/stuck subagents with `vibe kill <id>`. Do not wait idly with foreground sleeps longer than allowed by your tool; poll every few minutes.

## Reporting format

One file per confirmed finding: `~/signal-bug-hunt/findings/<you>/NNN-short-slug.md` containing:
- Title, severity (crash / hang / ASAN / wrong-profile / missing-profile), Python version(s) and timer(s) affected
- Exact reproducer: script(s) saved under `~/signal-bug-hunt/findings/<you>/NNN-short-slug/` plus the exact commands (docker image, wheel used, env)
- Observed output (trimmed crash log / ASAN report / decoded profile excerpt) vs expected
- How many runs reproduced it out of how many tried
- Root cause analysis with file:line references, if known (label it as hypothesis if unverified)
- Commit tested (git rev-parse HEAD of main: 6efc471)

Keep `~/signal-bug-hunt/status/<you>.md` up to date (every ~30 min): active subagents and their topics, explored angles,
dead ends, unconfirmed leads. The global coordinator reads these.
