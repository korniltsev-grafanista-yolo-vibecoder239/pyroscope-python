# opus-1 subagent: pprof (TOPIC=pprof)

Read /home/user/signal-bug-hunt/briefs/opus-1-common.md first and follow it. The wheel and capture harness are being
built by subagent opus-1-resolve into ~/signal-bug-hunt/artifacts/; until they appear, read code and write/run host-side
cargo tests and unit-level property tests (cargo -j 4, target under ~/.cache/opus-1-pprof/). If the harness is not
there when you need it, build your own minimal one and publish it under ~/signal-bug-hunt/artifacts/harness-pprof/.

## Hunting focus: pprof builder and stack shape
Code: rust/crates/pprof (lib.rs incremental builder, proto.rs, time_range.rs), rust/src/signal_backend.rs (how
stacks become pprof samples, frame order, deferred resolution into the builder), rust/crates/python-unwind
(max depth, truncation), rust/src/encode, rust/src/session.rs, rust/src/backend. git show 6efc471 (incremental pprof).
Angles:
- validity of produced pprof: string table index 0 empty, ids non-zero and unique, location/function dedup correct,
  sample_type/period_type/period/duration/time_nanos sane, no dangling ids, mapping table; decode with go tool pprof
  (Go at ~/throwaway-pr285-tstate-239/go/bin) and with a strict protobuf decoder. Reuse across uploads (incremental
  builder reset): do stale strings/functions/locations leak into the next profile or get mixed up?
- stack order (root-to-leaf vs leaf-to-root as expected by pyroscope) and truncation: deep recursion (100, 127, 128,
  129, 500, 2000 frames) - is the truncated stack the right end (leaf kept?), is there a marker, is [dropped: truncated]
  weight right; recursion with alternating functions.
- identical frames that differ only in line or only in file must not be merged; same function name in two files;
  same code object at different lines in the same stack.
- huge number of distinct stacks/functions in one interval (e.g. 50k generated functions via exec), string table growth,
  upload size limits, memory growth across many intervals (leak in builder).
- end-to-end against the real server: run grafana/pyroscope:2.3.1 in docker, upload with the signal profiler, query it
  back (profilecli or HTTP render API) and compare the flamegraph with the decoded raw upload: anything the server
  rejects or renders differently?
- fuzz/property-test the pprof builder in isolation (cargo test in rust/crates/pprof) with random sequences of
  add-sample / reset / encode and decode with a reference decoder (prost) checking round-trip of every sample.
Cover CPython 3.10-3.14 and both timers for end-to-end parts. Each candidate needs a reproduced failure.
