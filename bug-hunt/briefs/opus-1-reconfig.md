# opus-1 subagent: reconfig (TOPIC=reconfig)

Read /home/user/signal-bug-hunt/briefs/opus-1-common.md first and follow it. Hard deadline 2026-12-03T05:30Z; stop new
angles at 05:10Z, then only confirm reproducers and write FINDING.md. Everything written by 05:20Z. You have about
45 minutes, so be fast: reuse the existing harness, build nothing heavy.

Reuse: wheels ~/signal-bug-hunt/artifacts/wheels-6efc471/, capture harness/decoder ~/signal-bug-hunt/artifacts/harness/
(README.md there) and the weights harness ~/signal-bug-hunt/artifacts/harness-weights/ (measures per-thread CPU vs weight;
see ~/signal-bug-hunt/work/opus-1/weights/scripts/ for examples). Already-confirmed findings are listed in
~/signal-bug-hunt/status/opus-1.md; do not re-report them. Another team (codex-2) covers crashes/hangs of lifecycle steps;
your focus is whether the PROFILE CONTENT is correct after reconfiguration.

## Hunting focus: profile correctness across shutdown() + configure() with changed settings (Signal implementation)
In one process, run session A, pyroscope.shutdown(), then session B with different settings, each burning known CPU in
distinct functions, and decode both sessions' uploads (use different application_name per session to tell them apart).
Check that session B's profile reflects B's settings and only B's CPU:
- sample_rate change (100 -> 1000 -> 37): period and total weight vs CPU in B; no stale period from A.
- signal_timer change CTimer -> ITimer and ITimer -> CTimer: are A's per-thread timers removed (no double counting in B,
  weight within noise of CPU), and are threads that already existed armed in B?
- line_no change (LastInstruction -> First -> NoLine): lines in B follow B's mode (deferred resolver created with the right mode).
- tags / application_name / report_pid change: B's series labels correct, no A labels leaking.
- threads started while the profiler was stopped (between A and B), threads started during A that keep running into B,
  and threads that exit while stopped: all sampled correctly in B (CTimer) with correct weights; 3.10 vs 3.11+ hook paths differ
  (python/pyroscope/__init__.py _install_stack_threads), so cover 3.10, 3.12 and 3.14 at least.
- switching implementation Signal -> PySpy -> Signal in one process.
Write each reproduced finding as ~/signal-bug-hunt/work/opus-1/reconfig/NNN-slug/FINDING.md with scripts per the common rules.
