# opus-1-weights STATUS

Updated 2026-12-03T04:24Z (final, plus coordinator angles 1-3). Tested commit main 6efc471. Deadline 05:30Z (shortened); new angles stop at 05:10Z.

## Findings (reproduced)
- 001-ctimer-unregistered-threads-invisible: CTimer never samples Python threads not started via threading.Thread
  (_thread.start_new_thread, native threads via PyGILState_Ensure). 10/10 on 3.10-3.14. Weight is lost with no [dropped] frame.
- 002-ctimer-short-thread-cpu-truncated: CTimer timer starts at 0 on each thread's CPU clock, so threads with less CPU than
  one period get 0 weight and every thread loses cpu mod period. 5/5 versions, rates 100/250/1000.

- 003-itimer-undercounts-above-hz: ITimer total weight 0.305 at 2000 Hz, 0.122 at 5000 Hz (CTimer 1.000); kernel sends one SIGPROF per tick. Low severity.
- 004-signal-ignores-thread-tags: add_thread_tag/tag_wrapper return True, labels never applied in Signal (known TODO). Low.

- 005-ctimer-threads-starting-during-configure-never-armed: threads in threading._limbo (past _set_native_id) when
  configure() runs are never armed -> 0 weight for the session. 13/15 runs with enumerate() contention, 0/15 without. Root cause
  verified (unarmed set == _limbo set at registration).
- 006-shutdown-discards-undrained-ring-backlog: stacks still in the ring when the final upload is built are silently lost.
  Natural variant (load-dependent, needs >6400 stacks/s, i.e. ~12+ busy cores at 1000 Hz): 12.7-23.7% lost, 6/6 runs on a quieter
  host; the coordinator's loaded re-run did not exceed the cap. Deterministic variant added (repro_deterministic.sh: SIGPROF masked
  during the burn, unblocked right before shutdown): 16/16 runs on 3.10-3.14 lose 0.5-4.0 s of 4.0 s, 6/6 controls (0.1 s gap) complete.
- 007-itimer-charges-signal-blocking-threads-cpu-to-idle-thread: ITimer process-directed SIGPROF lands on an idle Python thread
  when the CPU-consuming thread blocks SIGPROF (native library thread or Python thread masking all signals); the idle
  time.sleep/Thread.join stack gets ~1.2-1.5 s for ~0.003 s CPU. 8/8 native + 4/4 python-thread runs, 3.10-3.14.

## Harness
- ~/signal-bug-hunt/artifacts/harness-weights (server.py capture of /push.v1.PusherService/Push, pb.py, decode.py)
- work/opus-1/weights/scripts: run.sh PYVER OUTDIR ENV.. (docker, --network none), weights.py, analyze.py, matrix.sh

## Verified OK (no bug)
- CTimer total weight vs summed thread CPU: 0.996-0.999 on 3.10-3.14, rates 100/250/1000, pure-python GIL-contended,
  sha/zlib GIL-releasing threads, sleeping threads get 0 weight, per-thread split matches thread CPU within 1-2%.
- Upload interval 1 s: per-upload totals 0.98-1.00 s per 1 s of CPU, sum matches.
- Restart (3 sessions shutdown/configure): no leakage between sessions, CTimer weights correct.
- Value unit cpu/nanoseconds, period = 1e9/rate, value = count*period.

## Dead ends / not reported
- Thread ids/names: documented as unsupported. Dynamic thread tags (add_thread_tag/tag_wrapper) silently dropped -> written up as 004 (low, known TODO).
- ITimer total weight is ~63% of CPU even at 100 Hz, and splits between threads are skewed. A plain C setitimer(ITIMER_PROF)
  test on this VMware host gives the same ~0.63 ratio (tick-based prof-time accounting), so it is host/kernel behaviour, not the SDK.
  ITimer at rates > HZ (C test: 2000 Hz -> 0.32, 5000 Hz -> 0.13): kernel sends at most one SIGPROF per check. Possible low-severity
  "ITimer undercounts above HZ" item, not written up.
- Deep stacks (200 frames) x 12 GIL-free threads @1000 Hz: ~16% [dropped: buffer_dropped], ~1.5% [dropped: contentions].
  Weight is accounted. Fixed drain rate (64 stacks / 10 ms) is a known TODO.
- Race: threads in _limbo (past _set_native_id, not yet in _active) during configure() would be missed. Not hit in 15 runs (200 threads).
- 3.10: threads already running at configure() never unregister (their _bootstrap_inner is not wrapped), so timers leak until session end. No weight impact.

- Persistent threads started before configure, across 3 sessions: 0.965-0.999 on 3.10/3.12/3.14. OK.
- Oversubscription 33 threads (sha/py/zlib) @250/1000 Hz: total 0.995/0.998, min per-thread 0.971. Overruns OK.
- Static tags, report_pid: correct series labels.
- Shutdown with TAIL=0 and a ring backlog: ~0.43 s (1.4%) silently lost (final snapshot before last drain). Bounded by ring
  size and only the last upload, not written up.
- gil_only ignored by Signal (gil_only=True and False give the same accurate per-thread CPU; PySpy gil_only=True drops GIL-free
  threads). Semantics difference, not reported.
- 3.14 subinterpreters (concurrent.interpreters): samples show only the subinterpreter frames (<module>:<script>;sub_burn) and
  lose the caller/thread context; a 10 ms sample with an empty stack appeared (opus-1-pprof is looking at empty stacks).
- 3.10: SDK wrapper frame _bootstrap_inner (pyroscope/__init__.py) appears as an extra frame in every thread stack. Cosmetic.

- Coordinator follow-ups (04:00Z): pre-existing threads on 3.11/3.13 CTimer 0.970-1.003 across 3 sessions (OK); ITimer at
  host baseline. Main-thread attribution with configure() called from a threading.Thread or a _thread thread, 3.10/3.12/3.14:
  main_burn 0.993-0.997, other 0.995-0.999 (OK). sample_rate 1 / 7 / 10000 CTimer on 3.12 and 3.14: 10000 -> 0.998-1.000;
  1 and 7 -> exactly floor(cpu/period) per thread (e.g. 1 Hz: 5.949 s -> 5.0 s; 7 Hz: 5.956 s -> 5.857 s = 41 periods),
  which is finding 002, nothing new.
- Single thread burning 200 ms right before shutdown(): 0.95 (100 Hz) / 0.99 (1000 Hz) of its CPU, i.e. at most one sample lost.

- Fork child (parent configure/burn/shutdown, then fork, child configure): child weights 0.993-1.000 CTimer on 3.10/3.12/3.14. OK.
- Thread ident reuse: the churn runs (002) start threads one after another, so glibc reuses pthread_t idents. Threads of 15/25 ms
  get exactly floor(cpu/period), so register/unregister handles reuse correctly (no lost or doubled timers).
- 3:1 duty-cycle threads (py75/py25): CTimer 0.990-1.000 per thread on 3.11/3.13. OK.

- Coordinator angles (04:16Z):
  (1) ITimer, SDK's own CPU charged to app stacks? No. SDK threads 0.220 s CPU; the idle main stack got 0.014 s for 0.025 s CPU;
      no_thread_state 0.061 s. No SDK thread blocks signals. Section added to 007.
  (2) docker --cpus=0.5 / 1.5 / --cpuset-cpus=3, 4 threads (2 sha + 2 py): CTimer totals 0.985/0.995/0.995, per-thread
      0.978-0.999. ITimer at the host ~0.6 baseline (per-thread 0.40-0.77, not separable from the VM effect). No bug.
  (3) Fast CPU/idle phase switching: per-thread totals correct, but within a thread the weight moves to the wake/yield call
      site (100/300 us bursts: 86% of CPU in bursts, 6% of weight). A plain C per-thread-CPU-timer program shows the same
      (4-8%), so it is kernel behaviour, NOT an SDK bug. See NOTE-kernel-short-burst-skew/NOTE.md.

## Final summary
Seven reproduced findings under work/opus-1/weights/, each with FINDING.md and a one-command repro.sh:
- 001 (missing-profile) CTimer never samples Python threads not started by threading.Thread (_thread.start_new_thread,
  native threads via PyGILState_Ensure); their CPU vanishes with no [dropped] frame. 10/10, 3.10-3.14.
- 002 (wrong-profile) CTimer loses each thread's last partial period; threads with < 1 period of CPU are never sampled
  (400 x 5 ms threads = 2 s CPU -> 0.000 s). All versions and rates.
- 003 (wrong-profile, low) ITimer undercounts above HZ (2000 Hz -> 0.305, 5000 Hz -> 0.122 of CPU; CTimer 1.000).
- 004 (wrong-profile, low, known TODO) add_thread_tag/tag_wrapper return True but labels are never applied in Signal.
- 005 (missing-profile) race: threads in threading._limbo during configure() are never armed under CTimer. 13/15 runs with
  _active_limbo_lock contention; root cause verified by probing _limbo.
- 006 (missing-profile) shutdown builds the final upload before the sampler drains the ring; everything still queued is
  silently lost. Deterministic variant 16/16 (0.5-4.0 s of 4.0 s lost, controls clean); natural variant needs > 6400 stacks/s.
- 007 (wrong-profile) ITimer charges the CPU of SIGPROF-blocking threads (native library threads, Python threads masking
  all signals) to an idle Python thread's sleep/join stack. 12/12 runs, 3.10-3.14.
Verified-correct areas and dead ends are listed above. ITimer's ~0.6 ratio on this host is a VMware/kernel ITIMER_PROF
effect, confirmed with a plain C baseline, and was not reported.
