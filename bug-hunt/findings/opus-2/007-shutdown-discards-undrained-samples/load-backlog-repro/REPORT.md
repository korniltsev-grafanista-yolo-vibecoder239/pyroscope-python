# 005 Under load the drain falls behind; shutdown silently discards the queued backlog (up to ~18 s of CPU), and the backlog is reported in later time windows

Severity: missing-profile (silent part) / wrong-profile (time skew; visible buffer_dropped overflow).
Affected: Signal profiler, seen with CTimer on Python 3.12 (mechanism is in version-independent Rust code; ITimer
can produce the same backlog when the process gets enough signals). Commit tested: main 6efc471,
wheel artifacts/pyroscope_io-1.4.0-cp312-*.whl, image python:3.12.16-slim.

## Reproducer
    ./005-shutdown-discards-ring-backlog/run.sh       (about 2.5 min; needs ~8+ idle cores, see note)
16 threading.Thread workers loop hashlib.sha256(8 MiB) (GIL released, stack
Thread._bootstrap;Thread._bootstrap_inner;Thread.run;worker;burn_hash) for 10 s, sample_rate=2000, upload_interval=5.
TAIL=0 calls pyroscope.shutdown() right after the workers finish; TAIL=3 sleeps 3 s (idle) first.
ACCOUNTING line: measured worker CPU (sum of time.thread_time) vs profiled worker stacks + all [dropped: *] markers.

## Observed (run-output.txt, 3 pairs)
    run  TAIL  measured  profiled  drop markers  silently missing
    1    0     63.0 s    62.7 s    0.33 s        0.03 s   (host busy; producers did not outrun the drain)
    1    3     125.5 s   112.5 s   13.0 s        0.01 s   third (idle) window holds 18.98 s of CPU
    2    0     117.7 s   89.7 s    9.6 s         18.35 s (15.6%)
    2    3     128.9 s   107.7 s   21.2 s        0.01 s   third (idle) window holds 18.16 s
    3    0     133.8 s   94.1 s    21.0 s        18.73 s (14.0%)
    3    3     117.2 s   109.8 s   7.4 s         0.01 s   third (idle) window holds 18.72 s
Same picture in 3 earlier ad-hoc pairs (TAIL=0 silent loss 3.0, 11.3, 18.6 s; TAIL=3 0.0 s each).
Whenever the ring saturates, about 18.5 s of CPU (a full ring of records) is queued; with an idle tail it shows up
in the next upload window, during which the process was idle (18.7 s of CPU in a 3 s window with no busy threads);
without the tail it is gone with no marker. Separately, 6-16% of the CPU is [dropped: buffer_dropped] (visible).

## Root cause
- rust/src/signal_backend.rs Signal::new sampler loop: sleep(10 ms) then session.drain(), and
  signal_sampler.rs drain() pops at most MAX_DRAIN_STACKS = 64 records per call, so the consumer is capped at ~6400
  records/s (the code's own TODO notes this). Producers (16 threads x ~1 record per tick) exceed it, the ring
  (python-unwind SLOTS = 65536 slots, ~11k records of 6 slots) fills, then pushes fail as buffer_dropped.
- On shutdown, rust/src/pyroscope.rs PyroscopeAgent::stop joins the agent thread, which takes the final snapshot
  (reporter.report) first; only afterwards shutdown() -> Signal::shutdown_thread stops the sampler thread, whose loop
  exits without a final drain. Records still in the ring, and anything drained after the final snapshot, are dropped
  without being counted in METRICS, so no [dropped: ...] marker appears.
- Records are attributed to the window in which they are drained, not when they were sampled, hence the time skew.
