# opus-1 subagent: weights (TOPIC=weights)

Read /home/user/signal-bug-hunt/briefs/opus-1-common.md first and follow it. The wheel and capture harness are being
built by subagent opus-1-resolve into ~/signal-bug-hunt/artifacts/; until they appear, read code and run host-side
cargo tests (cargo -j 4, target under ~/.cache/opus-1-weights/). If the harness is not there when you need it, build
your own minimal one and publish it under ~/signal-bug-hunt/artifacts/harness-weights/.

## Hunting focus: sample weights, accounting and thread attribution
Code: rust/src/signal_sampler.rs (overrun weighting via si_overrun), rust/src/signal_backend.rs (period accumulation,
record_dropped_stacks, [dropped: ...] pseudo-frames), rust/crates/ringbuffer (drop/overrun accounting),
rust/crates/signal-timer (ctimer.rs timer_create per thread, itimer.rs), rust/crates/python-unwind METRICS,
rust/src/pyroscope.rs, rust/src/session.rs (upload intervals, tags), python/pyroscope/__init__.py.
Git: git show 3370108 and 6efc471 for recent changes in this area.
Angles:
- total sample weight per upload vs the real CPU time consumed by the process (measure with time.process_time /
  resource / per-thread clock_gettime(CLOCK_THREAD_CPUTIME_ID) in the workload) for CTimer and ITimer, sample_rate 100
  and other rates (e.g. 7, 250, 1000): is the value unit right (nanoseconds? period) and the total within sampling noise?
- two- and N-thread workloads where threads burn known CPU ratios (e.g. 3:1), with and without the GIL contended
  (pure-python loops vs C code releasing the GIL like hashlib on big buffers, time.sleep, zlib): do weights split by
  CPU use? Idle/sleeping threads must not get CPU weight. gil_only=True vs False semantics.
- CTimer overrun weighting: heavy load where the handler is delayed (many threads, signal storms), does the
  overrun count inflate or lose weight? Is weight attributed to the right thread's stack?
- ringbuffer full / resolver slow: are drops accounted as [dropped: buffer_dropped] with correct weight, or silently lost?
- thread labels: report_thread_id, report_thread_name, report_pid, tags (and tag wrappers like tag_wrapper / add_thread_tag
  if present in the API): are samples attributed to the right thread id/name; threads renamed after start; thread id
  reuse after a thread exits and a new one starts; threads started before vs after configure(); main thread.
- weights across multiple upload intervals (upload_interval small, e.g. 1-2s): any sample counted twice or lost at the
  interval boundary? Sum over uploads vs CPU time.
Cover CPython 3.10-3.14 and both timers. Each candidate needs a reproduced decoded-profile comparison with numbers.
