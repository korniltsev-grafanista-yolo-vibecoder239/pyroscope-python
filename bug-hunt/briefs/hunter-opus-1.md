# Hunter opus-1 (claude)

Your name: opus-1. Findings dir: ~/signal-bug-hunt/findings/opus-1/. Status file: ~/signal-bug-hunt/status/opus-1.md.
Read ~/signal-bug-hunt/BRIEF.md first (shared rules, environment, spawning, reporting).

## Your focus area (other teams cover the rest; stray outside only after exhausting it)

Profile correctness (incorrect profiles): deferred name and line resolution (rust/crates/python-resolve, strings, lines v3_10/v3_11),
the pprof builder (rust/crates/pprof), ringbuffer drop/overrun accounting, CTimer overrun weighting, sample weights vs real CPU time,
line numbers for every LineNo mode (LastInstruction, First, NoLine - check python API), multi-line expressions, decorators, lambdas,
comprehensions (3.12 inlined comprehensions), generators/coroutines/asyncio tasks, class bodies, module-level code, exec/eval code,
non-ASCII / very long / compact vs non-compact unicode names and file names, code objects replaced or freed before resolution,
qualnames vs names, thread name/thread id labels and tags, report_pid etc., stacks in the wrong order or truncated,
two-thread workloads where weights must split according to CPU use. Compare decoded pprof output against ground truth
(e.g. py-spy implementation or the workload's known structure). Cover 3.10-3.14 and both timers.
