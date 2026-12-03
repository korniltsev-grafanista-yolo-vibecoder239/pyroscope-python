# 001: Signal profiler drops every stack deeper than ~256 frames; all of that CPU shows as one [dropped: truncated] frame

Severity: wrong-profile / missing-profile (the CPU weight is kept, but no stack information at all for deep code).
Affected: CPython 3.10, 3.11, 3.12, 3.13, 3.14 (all reproduced with repro.sh),
both SignalTimer.CTimer and SignalTimer.ITimer. Tested commit: main 6efc471, wheels in
~/signal-bug-hunt/artifacts/wheels-6efc471/. PySpy (the default implementation) on the same workload reports the full stacks.

Note for the coordinator: this matches the unwinder's code comments ("MAX_FRAMES bounds the walk", "Never publish a partial
stack"), so it is a design limit rather than a crash. But nothing user-facing says so (README.md, the
ProfilerImplementation.Signal docstring and stack.md never mention a depth limit). The limit is low compared with
CPython's default recursion limit of 1000. Switching from PySpy to Signal silently turns deep stacks (recursive
algorithms, AST visitors, deep framework/middleware stacks) into a single opaque frame. Reject it if design limits are out of scope.

## Reproduce
    ~/signal-bug-hunt/work/opus-1/pprof/001-deep-stacks-dropped-entirely/repro.sh            # all of 3.10..3.14
    ~/signal-bug-hunt/work/opus-1/pprof/001-deep-stacks-dropped-entirely/repro.sh 3.12       # one version
For each version, repro.sh runs deep.py in python:3.X-slim (docker via the sudo setpriv wrapper) with the 6efc471 wheel and a
capture server inside the container. It runs Signal/CTimer, Signal/ITimer and PySpy, each with sample_rate=100 and upload_interval=2.
deep.py uses exec to generate rec_D/leaf_D for D in 100,250,252,260,300,500, recurses to depth D, and burns 1 s of CPU at the leaf.
The complete expected stack is `<module> ; rec_D x(D+1) ; leaf_D ; burn_until` (D+4 Python frames). check.py reports
how many ms carry exactly that complete root-to-leaf stack, and what the rest of the weight went to.

## Observed (repro-output.txt, 3.12 CTimer; every phase used 1.00 s CPU per time.process_time)
    depth  python_frames  ms_with_complete_expected_stack
      100            104       990
      250            254      1010
      252            256         0
      260            264         0
      300            304         0
      500            504         0
    other stacks:
          3990ms  [dropped: truncated]
Same picture on 3.14. On 3.10 (and 3.11) the boundary is one frame later: 256 Python frames still pass, 257+ are dropped.
On 3.12+ the entry shim frame also counts towards the limit. With ITimer, the same depths are dropped (absolute ms are lower on this host because
the kernel delivers only ~62% of ITIMER_PROF signals, which also happens with plain signal.setitimer, so that part is not an SDK issue).
PySpy, same workload, 3.12: 1070 / 990 / 1140 / 1050 / 990 / 840 ms with the complete expected stack for every depth, and no other stacks.
Reproduced on all 5 versions x both timers: repro-output.txt (3.10, 3.12, 3.14) and repro-output-3.11-3.13.txt, plus 6 earlier ad-hoc Signal runs; every Signal run reproduced it (16/16).

## Expected
A deep stack should keep its frames in the profile, at least a truncated stack that keeps the root, ideally with a
truncation marker frame, like py-spy does (py-spy also has no 256 limit). At the moment 100% of the CPU of any code running deeper
than 255/256 frames lands in one root-level `[dropped: truncated]` node with no caller or callee information.

## Root cause
rust/crates/python-unwind/src/lib.rs:43 `MAX_FRAMES = 256`. In walk() (lib.rs:217-218), `if visited == MAX_FRAMES { return Err(Error::Truncated) }`
counts skipped C-stack/interpreter-owned frames too. handler() (lib.rs:107-109) then discards the whole stack ("Never publish a partial stack"),
and the period count goes to METRICS.truncated. rust/src/signal_backend.rs:118-133 record_dropped_stacks then emits it as the single frame
`[dropped: truncated]`. The ring buffer slot size and the resolver's MAX_FRAMES (rust/crates/python-resolve/src/lib.rs:103) use the same limit.
The [dropped: truncated] weight itself is accounted correctly (it equals the dropped CPU time).
