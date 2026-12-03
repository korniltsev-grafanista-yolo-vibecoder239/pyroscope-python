# opus-1-reconfig status (updated 2026-12-03T04:39Z, final)

Harness: scripts/reconfig.py + analyze.py + run.sh (multi-session A/B/C..., roles main, P pre-existing, L started in
session k and continuing, M started while stopped, E exits while stopped; per-role CPU via thread_time vs per-session
weight; labels, period, line mode per session).

## Findings
- 001 CTimer: a thread that inherits the OS tid of a never-unregistered thread (3.10 thread running before the hooks
  were installed; _DummyThread on all versions) is never sampled; across sessions the stale tid is re-armed on an
  unrelated native thread ([dropped: no_thread_state] weight).

## Explored, no bug
- Sessions in one process on 3.10/3.11/3.12/3.14: rate 100->1000->37->250, CTimer<->ITimer, LineNo last->first->none,
  Signal->PySpy->Signal, tags/app name/report_pid changes. Per-session period = 1e9/rate, labels only from that session
  (no leakage, pid only when report_pid), lines follow the session's line_no, time_nanos/duration per session,
  CTimer weight per role within 1-3% of CPU (incl. threads started during A that keep running, started while stopped,
  exiting while stopped; also CTimer after ITimer session where hooks are installed late). ITimer low = known host issue,
  PySpy over-count under oversubscription = PySpy behaviour.
- 3.13: CTimer 1000 -> ITimer 100 -> CTimer 37 -> PySpy -> CTimer 100 (first): all CTimer sessions within tail-loss
  noise (finding 002), lines per mode, labels per session.
- fork between sessions (scripts/forkreconf.py, 3.10/3.12/3.14): parent A CTimer 100, shutdown, fork, child CTimer 250
  and parent CTimer 1000 (with a thread that kept running from A): every role's weight within 1-2% of its CPU, periods
  correct, no cross-process leakage.
- Code reading: Resolver is per session (no global name/line cache), ring buffer drained and drop counts reset at
  session start, timers/handler dropped at session end; no stale state across sessions except the thread registry
  (LIVE + per-tid CTimer map) -> finding 001.

- 001 at the default pid_max (4194304) was not demonstrated: thread churn on the loaded host was ~1.4k/s (~50 min to
  wrap); stopped at ~160k tids. All 001 runs use a per-pidns pid_max=2000 (host value untouched, verified).

- 16 back-to-back sessions (3.12, rates 100/1000/250/37/500, CTimer/ITimer, all line modes, 0.4 s each, up to ~35
  threads): labels/periods/lines correct every session. CTimer weight ratio drops to 0.37-0.63 at 37 Hz and ~0.8 at
  100 Hz with many threads: threads with < 1 period of CPU per session get 0. That is finding 002 (tail below one period
  lost), amplified by restarts because each session's attach creates fresh per-thread timers (residue lost per thread per
  session). Not reported separately; worth adding as a note to 002.

## Unconfirmed leads
- A SIGPROF handler invocation still running on some thread when session A is dropped could push one A record into the
  ring after session B's start-of-session drain (counted with B's period). Code reading only, at most one sample; not pursued.

## Final summary
One finding (001, three variants A/B/C, all reproduced in docker with the 6efc471 wheels, one-command repro.sh /
run_tid_any.sh in the finding directory). Profile content across shutdown()+configure() with changed sample_rate,
signal_timer, line_no, tags, application_name, report_pid, implementation switches and fork was otherwise correct on
3.10-3.14. Root cause of 001: the process-wide CTimer thread registry (LIVE ident->tid in rust/src/signal_backend.rs
plus the per-tid timer map in rust/crates/signal-timer) never forgets threads that exit without unregister_thread()
(3.10 threads already running at hook install, _DummyThread on all versions).
