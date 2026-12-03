# opus-1-pprof STATUS
Updated: 2026-12-03T04:07Z. Tested commit main 6efc471, wheels ~/signal-bug-hunt/artifacts/wheels-6efc471/.

## Findings (reproduced, with FINDING.md + one-command repro.sh)
- 001-deep-stacks-dropped-entirely: any stack with >256 Python frames (3.10/3.11) or >255 (3.12+, the entry shim counts) is discarded whole;
  100% of its CPU becomes one root-level "[dropped: truncated]" frame. PySpy shows the full stacks. All 5 versions x CTimer/ITimer, 16/16 runs.
  It is intended by the unwinder code comments (MAX_FRAMES=256, never publish a partial stack) but not documented for users. Coordinator decides whether it counts.
- 002-py310-ctimer-injects-sdk-thread-frame: CPython 3.10 + CTimer, every threading.Thread stack has an extra
  `_bootstrap_inner (pyroscope/__init__.py:233)` frame, from the 3.10 thread-exit hook wrapper. Not with ITimer, PySpy or 3.11. Low severity. 2/2 runs.

- 003-cpu-samples-skid-to-sleep-wakeup (round 2): with short CPU bursts between sleeps (4 threads: 50 us work + 5 ms sleep), CTimer puts
  63-94% of the weight on the time.sleep line and only 6-41% in the work function, where >=70% of CPU is spent (ground truth = calls x burst).
  PySpy gets 96-100%. 3.10/3.12/3.14, 100 and 1000 Hz, 12/12 runs with >=2 threads. ITimer loses ~90% of that CPU; the no-SDK
  setitimer control shows the same kernel loss (1 of 26 signals). Hypothesis: tick-based CPU-timer expiry, caught up at wakeup. Kernel-mechanism limitation; coordinator decides.

## Round 2 angles (coordinator request 03:55Z)
1. Multi-window uploads with rotating stack sets (6 sets x 1.5 s, upload_interval=1, 1000 Hz) x LastInstruction/First/NoLine x 3.10-3.14 (15 runs):
   the strict validator harness/validate.py found no violations in any real upload (string_table[0]="", no duplicate strings, dense unique ids 1..n,
   function/location dedup, no dangling or unused ids, values >0 and multiples of period, one sample per stack). Every window holds only the sets of
   phases that overlap it, with weights within 1% of 1000 ms per set-second, and the lines are right for every mode. All earlier Signal uploads in out/ also validate. No bug.
2. upload_interval=1 with bursts at 1000 Hz (8x50-deep, 16x200-deep, 32x245-deep GIL-free hashlib threads, up to ~8 cores): in every window,
   (real + [dropped]) weight / CPU burned in that window = 0.97-1.01. No spill into neighbouring windows and no unaccounted loss. buffer_dropped never
   triggered: the drain kept up even at ~8000 samples/s on this shared host. No bug.
3. 120 threads with distinct stacks, CTimer 1000 Hz: per-thread weight/thread CPU 0.91-1.05 (median 1.00); [dropped: contentions] 0.6-3% and
   accounted. No bug. The pre-burst window of this run (threads polling with 5 ms sleeps) showed only 50% of CPU, which led to finding 003.

## Explored, no bug (round 1)
- Host property test rust/crates/pprof/tests/hunt_fuzz.rs (uncommitted, in worktree tw/hunt-opus-1-pprof): 400 seeds of random
  add_sample / take_profile_and_reset / StringTable clear|new windows, prost decode. Checked string_table[0]="", ids nonzero and unique,
  function/location dedup, no dangling ids, period/time/duration, and complete root-to-leaf stacks + weights against a model. PASS.
- go tool pprof -raw accepts all captured uploads; time_nanos/duration_nanos windows are contiguous.
- e2e vs grafana/pyroscope:2.3.1 (connect push, SelectMergeProfile query): shape workload (same name in two files, same fn at two lines,
  methods, nested, unicode name, alternating f/g recursion) for 3.10-3.14 x CTimer/ITimer gives server == raw upload exactly, for every stack and weight.
  The [dropped: truncated] pseudo-frame (empty filename) is kept by the server.
- Stack shapes vs PySpy on 3.10-3.14 (3.13/3.14 __init__ shim, sorted key callback, generator, asyncio, property, comprehension): identical.
- Frame order root-to-leaf correct; LineNo.NoLine / First give the correct location dedup.
- Churn: 40 one-second windows x 2000 new exec'd functions at 1000 Hz: no stale or cross-window strings/functions, valid shapes, RSS growth
  equals the no-profiler baseline (no builder leak). The rare [dropped: resolve_error] comes from freed code objects (deferred resolution, by design).
- Restart (shutdown -> configure with another app name): ring buffer and METRICS are drained at session start, no leak into the new session.
- Signal + mem_enabled + tags: both series uploaded with the right labels.
- 50k exec-generated functions (100-char names) in one 10 s window at 1000 Hz: 7237 distinct stacks, 876 KB pprof, server accepted it and the query equals the raw upload.

## Notes / not reported
- ITimer gives ~38% fewer samples than process CPU on this host. Plain Python signal.setitimer(ITIMER_PROF) without the SDK shows the
  same ~62% delivery ratio (kernel 7.0, NO_HZ_FULL, HZ=1000) -> host kernel effect, not an SDK bug. FYI for weights.
- A thread with no Python frames (e.g. _thread.start_new_thread(hashlib.pbkdf2_hmac, ...)) under ITimer produces an empty-stack sample; the
  server silently drops it. PySpy (gil_only=True) also omits that thread. Not reported.
- Server limits (16000 samples, 4 MiB per profile) apply equally to PySpy; with Signal's label-free aggregation and the GIL they are not
  realistically reachable in one window. Not tested further.

## Harness
work/opus-1/pprof/harness: run.sh (capture server in container), run2.sh (NET=opus1pprof UPSTREAM=... proxies to a real server),
proxy.py, summ.py (RLE stack totals), query.py (server SelectMergeProfile), byphase.py.
Pyroscope test server container opus1-pprof-pyroscope and network opus1pprof were removed at 03:57Z; run2.sh needs them recreated (docker network create opus1pprof; docker run -d --name opus1-pprof-pyroscope --network opus1pprof -p 127.0.0.1:14040:4040 grafana/pyroscope:2.3.1).
## Final summary
Round 1 and the round-2 angles (1-3) are done. 3 findings: 001 deep stacks dropped (by design, not documented); 002 3.10 CTimer injected SDK frame;
003 CTimer CPU of short bursts attributed to the sleep/wakeup line (kernel timer mechanism, wrong profile vs PySpy). No pprof validity, window
reset, backlog/spill or many-thread accounting bug in real uploads. Stopped at 04:06Z.
