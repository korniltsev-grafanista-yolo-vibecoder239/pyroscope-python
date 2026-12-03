<!-- opus-1 finding 018-py311-samples-at-c-to-python-entry-dropped-read-errors, promoted from ~/signal-bug-hunt/work/opus-1/diffapps/001-py311-c-callback-entry-read-errors (found by subagent opus-1-diffapps) -->

# 001: CPython 3.11/3.12: samples taken while C code enters the eval loop are dropped ([dropped: read_errors] / [dropped: invalid_code_type])

Severity: missing-profile, low (0.05-0.5% of samples in a dense C -> Python callback loop; the loss is visible as a
`[dropped: read_errors]` / `[dropped: invalid_code_type]` frame, the surviving stacks are correct).
Affected: CPython 3.11 (3.11.18-slim) and 3.12 (3.12.16-slim), Signal CTimer and ITimer. Never seen on 3.10, 3.13, 3.14.
Which callback path hits it depends on the C stack contents: on 3.11 map(tiny) (read_errors), on 3.12 re.sub with a
Python repl (invalid_code_type) and dict/sorted/pickle callbacks (read_errors).
Commit tested: main 6efc471, wheels ~/signal-bug-hunt/artifacts/wheels-6efc471/.

## Reproduce

    ~/signal-bug-hunt/findings/opus-1/018-py311-samples-at-c-to-python-entry-dropped-read-errors/repro.sh 2

repro.sh runs entry.py through ~/signal-bug-hunt/artifacts/harness/run.sh (python:3.X-slim, --network none, capture
server, decoder) at sample_rate=1000 for 6 s CPU, MODE=map, MODE=re and MODE=pycall, CTimer and ITimer, 3.10-3.14, and prints the
`[dropped: ...]` totals of the decoded uploads. Output of my runs: run-output.txt (map/pycall, 2 runs) and run-output-2.txt (map/re/pycall, 1 run, after adding MODE=re).

entry.py MODE=map runs `for _ in map(tiny, range(10000)): pass` in a loop, where `tiny(x): return x`. Each map step is a C
-> Python call that enters a fresh `_PyEval_EvalFrameDefault`. MODE=pycall does the same work with direct Python -> Python
calls (inlined in the same eval loop, no C entry).

## Observed vs expected

Expected: every sample is a complete stack `<module> ; go_map ; [tiny]` (line-level), no dropped samples (no foreign
threads, no freed code, depth 4).

Observed (sample counts are the weight / 1e6 ns at 1000 Hz):

    map    ctimer 3.11: 4, 8 read_errors per ~5980 samples (runs 1, 2); earlier runs of the same workload: 11, 17, 23, 16, 18
    map    itimer 3.11: 10, 10 per ~3560 (earlier: 8, 9, 5, 10)
    map    3.10 / 3.12 / 3.13 / 3.14: 0 read_errors in all runs (ctimer and itimer)
    pycall 3.11 (control, no C -> Python entry): 0 read_errors in all runs (5 runs)

All non-dropped stacks are correct complete stacks (checked with cmp.py: `<module> ; w_entry ; loop ; go ; tiny`
with the right lines). Reproduced 18/18 runs on 3.11 map mode (ctimer + itimer, incl. run-output-2/3), 0 on 3.10/3.13/3.14 and on
the pycall control. The rate scales with C -> Python entry density: realistic callback workloads with more work per callback
(re.sub with a Python repl doing a 100-iteration loop, json object_hook/default) showed 0 read_errors in 2 x ~6000 samples
at 1000 Hz on 3.11, so in practice this is a small, visible loss that only matters for very dense C -> Python callback code
(map/filter/sorted key with trivial lambdas, per-element callbacks). On 3.12 the same loss shows up as
`[dropped: invalid_code_type]` in re.sub (3-7 per ~6000 samples at 1000 Hz, 6/6 runs, see below; also seen by
opus-1-interplay as a lead).

3.12 / other versions, re.sub with a Python repl function (wl.py MODE=re, 1000 Hz, 6 s CPU, CTimer; run from
~/signal-bug-hunt/work/opus-1/diffapps/wl; the same workload is entry.py MODE=re, included in repro.sh):

    re 3.12: 3, 4, 4, 3 [dropped: invalid_code_type] per ~5980 samples (4/4 runs), plus 1 in an earlier 100 Hz ITimer run
    re 3.10 / 3.11 / 3.13 / 3.14: 0 drops (3 runs each)
    repro.sh run 2 (run-output-2.txt): map 3.11 ctimer 15, itimer 18 read_errors; re 3.12 ctimer 6, itimer 7 invalid_code_type;
      re 3.11 itimer 1 read_errors; 0 drops (other than no_thread_state) on 3.10/3.13/3.14 and pycall
    builtins 3.12 (dict with Python __hash__, sorted with __lt__, pickle __reduce__): 5 and 1 read_errors in 2 of 4 runs

No wrong stacks: across 45 Signal/PySpy captures of these workloads on 3.11/3.12 (~227 s CPU) every non-dropped Signal stack
was a complete `<module> ; ...` stack of the expected workload frames; the window only costs samples, it does not invent
frames (the only malformed stack seen was a PySpy one).

Rate vs entry density (run-output-3.txt, 3.11 CTimer 1000 Hz, 3 runs each): MODE=map (trivial callback) 11, 17, 9
read_errors; MODE=mapsmall (same loop, callback runs a 30-iteration loop, so several times fewer C -> Python entries per
CPU second) 6, 0, 0. The loss tracks the number of eval-loop entries, not the number of samples.

## Root cause hypothesis (not verified with a debugger)

CPython 3.11 `_PyEval_EvalFrameDefault` prologue (Python/ceval.c):

    _PyCFrame *prev_cframe = tstate->cframe;
    cframe.use_tracing = prev_cframe->use_tracing;
    cframe.previous = prev_cframe;
    tstate->cframe = &cframe;          // (1) new on-stack cframe published
    frame->is_entry = true;
    frame->previous = prev_cframe->current_frame;
    cframe.current_frame = frame;      // (2) only now initialized

A SIGPROF between (1) and (2) makes the unwinder read `tstate->cframe->current_frame`
(rust/crates/python-unwind/src/lib.rs:204-209, `current_frame()` reading THREAD_FRAME then CFRAME_FRAME) from an
uninitialized C stack slot. That slot usually holds leftovers of earlier calls at the same depth, including the profiler's own
signal handler frames, so the read faults or hits a non-code object and `walk()` (lib.rs:211-246) drops the whole stack.
The window is hit once per C -> Python entry, so its share grows with callback density. 3.12 has the same prologue shape (`tstate->cframe = &cframe` before `cframe.current_frame = frame`),
there the stale value is usually benign, giving only rare invalid_code_type drops. 3.13+ removed _PyCFrame
(tstate->current_frame is set after the frame is linked), consistent with zero drops there.

A possible mitigation (not tried): on 3.11/3.12, when the walk from `tstate->cframe->current_frame` fails, retry from
`tstate->cframe->previous->current_frame`, which is consistent during the window and gives the caller's stack (the
interrupted thread is executing the C call there anyway).

## Coordinator verification (opus-1)

Re-ran at ~04:41Z (CTimer, 1000 Hz, 6 s): 3.11 MODE=map 11 of ~5983 samples (0.2%) [dropped: read_errors]; 3.11 MODE=pycall control 0; 3.12 MODE=map 0. Reproduced 1/1 by coordinator (subagent 13/13 on 3.11). The 3.12 extension in the write-up (re.sub / dict / sorted / pickle callbacks) was not re-run by the coordinator; the coordinator 3.12 map run had 0 drops. Low severity (accounted as a drop, small share), but it shows the 3.11 unwinder reading tstate->cframe->current_frame from a not-yet-initialized _PyCFrame in the eval-loop prologue (hypothesis); the crash-focused team (codex-1) may care that the walk starts from an uninitialized stack slot. Root-cause line refs are the subagent's hypothesis, not debugger-verified.

Commit tested: main 6efc471 (wheels ~/signal-bug-hunt/artifacts/wheels-6efc471). Reproducer scripts: ~/signal-bug-hunt/findings/opus-1/018-py311-samples-at-c-to-python-entry-dropped-read-errors/.
