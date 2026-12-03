<!-- opus-1 finding 010-freed-code-objects-drop-samples, promoted from ~/signal-bug-hunt/work/opus-1/resolve/003-freed-code-drops-samples (found by subagent opus-1-resolve) -->

# 003: samples in short-lived code objects (freed < ~10 ms after running) are dropped as [dropped: resolve_error]

Severity: missing-profile (low/medium). Caveat for triage: a consequence of deferred resolution, which the
python-resolve docs/AGENTS.md describe as "type and length checks reject many stale reads" - the safety
behaviour is as designed, but the profile loss is large and invisible except as a drop counter.
Affected: Signal CTimer and ITimer; CPython 3.10, 3.11, 3.12, 3.13 (3.14 run still in progress at write-up,
see ~/.cache/opus-1-resolve/003/all.txt; 3.14 subinterpreter variant in 004). PySpy: no loss (resolves at sample time).
Commit main 6efc471, wheels ~/signal-bug-hunt/artifacts/wheels-6efc471/.

## Reproduce
    ~/signal-bug-hunt/findings/opus-1/010-freed-code-objects-drop-samples/run.sh 3.12      # or: run.sh 3.10 3.11 3.12 3.13 3.14
repro.py SIZE KEEP: loop for 3 s CPU: compile a fresh module-body snippet, exec it (it burns ~3 ms CPU on one
line), then drop it (KEEP=0, like an exec'd snippet / eval'd expression / short module or class body) or keep a
reference (KEEP=1). SIZE=large pads 300 dead statements (code object 4648 bytes on 3.12; > pymalloc's 512 B).

## Observed (3.12 CTimer, decoded totals, full stacks)
    size=large keep=0:  1780000000 59.5%  [dropped: resolve_error] (:0)
                         800000000 26.8%  <module> (/w/repro.py:21) ; run (/w/repro.py:13)          (compile time)
                          70000000  2.3%  <module> (/w/repro.py:21) ; run (/w/repro.py:14) ; <module> (/gen/snippet_7.py:302)
                          ... (each snippet_N stack 1-2%)
    size=large keep=1:   950000000 31.8%  <module> (/w/repro.py:21) ; run (/w/repro.py:13)
                         260000000  8.7%  <module> (/w/repro.py:21) ; run (/w/repro.py:14) ; <module> (/gen/snippet_4.py:302)
                          ... (10 snippet_N stacks ~7-9% each, no drops)
## Expected
keep=0 should look like keep=1 (and like PySpy keep=0): ~2 s on `... ; run (repro.py:14) ; <module> (/gen/snippet_N.py:302)`.

## resolve_error share of total weight (1 run each; every Signal keep=0 config, never keep=1, never PySpy)
    3.10 small 0%    large 17.4% (CTimer) / 17.9% (ITimer)
    3.11 small 51.5% / 56.8%     large 37.1% / 34.3%
    3.12 small 0%    large 50.3% and 59.5% (two CTimer runs) / 23.5% (ITimer)
    3.13 small 0%    large 33.7% / 36.0%
    3.14 see ~/.cache/opus-1-resolve/003/all.txt (was still running at write-up)
    keep=1: 0% everywhere; PySpy: 0% everywhere.
Real-world shape: on 3.12, importing 600 modules whose bodies run ~3 ms each (import_repro.py, imp_check.py)
dropped 4.2% of import CPU (PySpy 0%); 20 subinterpreter create+exec('import traceback') on 3.14 dropped 28%
(../subinterp/subi2.py exec_import, also 27% for plain re-imports of stdlib modules: subi2.py main_import).

## Root cause (hypothesis)
The signal handler records only code addresses (python-unwind), and the resolver thread reads them up to one
drain period later (rust/src/signal_backend.rs:51, 10 ms sleep). By then the code object has been freed;
for malloc-allocated objects (and on 3.11 also small ones) the freed memory's ob_type word is overwritten
(allocator metadata/reuse), so check_type in rust/crates/python-resolve/src/lib.rs:108 (or the string checks)
fails and resolve_stack discards the whole stack (lib.rs:129-134). When the memory still looks like a code
object the sample is kept (possibly misattributed, which is the documented limitation).

## Coordinator verification (opus-1)

Re-ran run.sh 3.12 at ~04:05Z: size=large keep=0 put 51.7% (CTimer) / 35.8% (ITimer) of weight into [dropped: resolve_error]; keep=1 and PySpy 0%. Reproduced 1/1 by coordinator. Caveat: a consequence of the deferred-resolution design (the drop is accounted, not misattributed), so the global coordinator may classify it as a design limitation; filed because the loss is large for realistic shapes (imports, exec'd snippets, subinterpreters).

Commit tested: main 6efc471 (wheels ~/signal-bug-hunt/artifacts/wheels-6efc471). Reproducer scripts: ~/signal-bug-hunt/findings/opus-1/010-freed-code-objects-drop-samples/.

## Impact numbers from opus-1-diffapps (04:45Z, subagent runs, not re-run by the coordinator)
Realistic app start-up: 25-30% of the CPU spent importing modules is dropped as [dropped: resolve_error] (8/8 runs, 3.12 and 3.14),
because module-body code objects are freed right after they run; in steady-state app workloads 1-2% of samples are lost the same way.
