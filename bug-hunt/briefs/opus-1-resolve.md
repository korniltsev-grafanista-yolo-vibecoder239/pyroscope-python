# opus-1 subagent: resolve (TOPIC=resolve)

Read /home/user/signal-bug-hunt/briefs/opus-1-common.md first and follow it.

## Infrastructure duty (do this first, quickly)
1. Check ~/signal-bug-hunt/artifacts/ for an existing manylinux x86_64 wheel set of main 6efc471. If none, build it
   (docker buildx build --platform=linux/amd64 --build-arg=PLATFORM=x86_64 --output=OUTDIR -f docker/wheel.Dockerfile .,
   via the sudo setpriv docker wrapper from BRIEF.md, after git submodule update --init kindasafe py-spy dd-trace-py),
   copy the wheels to ~/signal-bug-hunt/artifacts/wheels-6efc471/ and append a line to ~/signal-bug-hunt/artifacts/README.md
   (commit, flags, which python versions are covered). Before starting the build, create
   ~/signal-bug-hunt/artifacts/BUILDING-manylinux-wheel-6efc471 (and first check for ANY BUILDING-* lock file about a manylinux wheel from another team; if one exists, wait for that build instead of building) containing your session name so others do not duplicate it;
   remove it when done.
2. Build and publish the upload-capture harness (see common rules point 5) under ~/signal-bug-hunt/artifacts/harness/
   if nobody has yet: a capture HTTP server (python stdlib is fine) that saves each uploaded pprof (handle gzip and the
   multipart/raw body formats the Rust uploader actually uses - read rust/src/session.rs and rust/src/backend) and a
   decoder that prints every sample as a full root-to-leaf stack (function name, file name, line) with labels and value,
   plus aggregated totals. Document a one-line docker run command that installs the wheel into python:3.X-slim and runs
   a workload against the capture server.

## Hunting focus: deferred name and line resolution
Code: rust/crates/python-resolve (lib.rs, strings.rs, lines.rs, lines/v3_10.rs, lines/v3_11.rs), rust/src/signal_backend.rs,
rust/src/signal_sampler.rs, rust/crates/python-unwind, rust/crates/python-offsets. Python API: python/pyroscope/__init__.py
(line_no=LineNo.LastInstruction / LineNo.First / LineNo.NoLine).
Build workloads whose ground truth is known exactly (each hot function burns CPU at a known line), and compare the
decoded profile's complete stacks, function names, file names and line numbers against ground truth, for CPython
3.10, 3.11, 3.12, 3.13, 3.14 and both timers (SignalTimer.CTimer and SignalTimer.ITimer) and all three LineNo modes.
Compare against what PySpy implementation reports for the same workload where useful.
Angles (pick the most promising first, cover as many as you can):
- line numbers for every LineNo mode; multi-line expressions (hot call in a continuation line), long functions with
  line deltas > 127 / big jumps (linetable encoding edge cases), very large line numbers (> 65535), EXTENDED_ARG,
  functions with no line info, line number of the caller frame (the call site, not last instruction offset off-by-one)
- decorators (functools.wraps), lambdas, nested functions, closures, class bodies, module-level code, exec/eval
  and compile() with custom filenames like <string>, 3.12+ inlined comprehensions (PEP 709), generator expressions,
  generators, coroutines, asyncio tasks, async generators
- qualnames vs names (what does the pprof function name contain? is it consistent across versions and with PySpy?)
- non-ASCII function and file names (latin-1 1-byte kind, UCS-2, UCS-4 e.g. emoji, compact vs non-compact strings,
  e.g. str subclasses or strings created via the C API), very long names (> any internal length cap), empty names
- code objects created and freed before deferred resolution happens (exec of freshly compiled code in a tight loop,
  types.FunctionType with replaced __code__, code.replace(co_name=...)), and reuse of freed memory by another code object:
  does the profile show wrong names/lines/garbage strings?
Every candidate must be a reproduced, decoded-profile comparison. Write results per the common rules.
