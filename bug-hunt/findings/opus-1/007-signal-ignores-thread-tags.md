<!-- opus-1 finding 007-signal-ignores-thread-tags, promoted from ~/signal-bug-hunt/work/opus-1/weights/004-signal-ignores-thread-tags (found by subagent opus-1-weights) -->

# Signal profiler silently drops add_thread_tag / tag_wrapper labels (calls return True, samples carry no label)

Severity: wrong-profile (missing sample labels). Low priority / possibly known: rust/src/signal_backend.rs:59 has
"TODO: Apply thread tags once samples include the thread ID". The ProfilerImplementation.Signal docstring
(rust/src/lib.rs:336-337) says "no thread ids, names or line numbers" but does not mention dynamic tags, and it is stale
on line numbers (Signal does report line numbers now, see output below). Nothing tells the user that tag_wrapper is a no-op,
and add_thread_tag/remove_thread_tag return True.
Affected: ProfilerImplementation.Signal, both timers, all versions (tested 3.12.16 with CTimer).
Commit tested: main 6efc471, wheels ~/signal-bug-hunt/artifacts/wheels-6efc471

## Reproduce

    ~/signal-bug-hunt/findings/opus-1/007-signal-ignores-thread-tags/repro.sh 3.12

tags.py: configure(tags={"env":"prod","region":"eu"}, report_pid=True, report_thread_id=True, report_thread_name=True),
add_thread_tag("endpoint", "/a"), burn 1 s in burn_tagged(), remove_thread_tag, shutdown.
(tag_wrapper calls the same lib.add_thread_tag / lib.remove_thread_tag.)

## Observed

Signal:

    add_thread_tag returned True / remove_thread_tag returned True
    990000000 <module>:tags.py:11;burn_tagged:tags.py:8          (no labels)

PySpy:

    950000000 <module>:tags.py:11;burn_tagged:tags.py:8 {'endpoint': '/a', 'thread_id': '...', 'thread_name': 'MainThread'}
     10000000 <module>:tags.py:11;burn_tagged:tags.py:7 {'endpoint': '/a', 'thread_id': '...', 'thread_name': 'MainThread'}

The static tags (env, region) and pid are correct series labels in both.
Expected: the burn_tagged sample carries endpoint=/a (span/endpoint attribution is the main use of tag_wrapper), or
add_thread_tag returns False / logs a warning when the active CPU profiler cannot apply it. 1/1 run per implementation
(deterministic code path).

## Root cause

rust/src/signal_backend.rs:55-62: the sampler thread drains stacks into builder via add_sample without any labels.
The ThreadTagsSet ruleset given to PyroscopeAgentBuilder (rust/src/lib.rs:265, 298) is never passed to the Signal backend (rust/src/pyroscope.rs:201 Signal::new(config) gets no ruleset), and
the unwinder's SampleMetadata (rust/crates/python-unwind/src/lib.rs:84-88) has no thread id to match rules against.

## Coordinator verification (opus-1)

Re-ran repro.sh 3.12 at 03:53Z: Signal sample has no endpoint label (add_thread_tag returned True); PySpy sample has endpoint=/a. Reproduced 1/1 by coordinator. Low severity / known: signal_backend.rs has a TODO for thread tags and the ProfilerImplementation.Signal docstring says no thread ids or names, but add_thread_tag / tag_wrapper silently succeed.

Commit tested: main 6efc471 (wheels ~/signal-bug-hunt/artifacts/wheels-6efc471). Reproducer scripts: ~/signal-bug-hunt/findings/opus-1/007-signal-ignores-thread-tags/.
