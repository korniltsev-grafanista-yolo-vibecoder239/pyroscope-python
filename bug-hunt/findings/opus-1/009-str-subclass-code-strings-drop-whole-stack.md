<!-- opus-1 finding 009-str-subclass-code-strings-drop-whole-stack, promoted from ~/signal-bug-hunt/work/opus-1/resolve/002-str-subclass-drops-stack (found by subagent opus-1-resolve) -->

# 002: a frame whose co_filename / co_name / co_qualname is a str subclass drops the whole stack as [dropped: resolve_error]

Severity: missing-profile (low). Valid Python: compile(src, StrSubclass(...), 'exec') keeps the subclass object
as co_filename on CPython 3.10-3.14 (verified); code.replace(co_name=StrSubclass(...)) likewise. Every sample
whose stack contains such a frame is lost from the profile (only a [dropped: resolve_error] counter remains).
PySpy cannot read that frame either, but it keeps the rest of the stack (callers + weight attribution).
Affected: Signal CTimer and ITimer, CPython 3.10, 3.11, 3.12, 3.13, 3.14. Commit main 6efc471,
wheels ~/signal-bug-hunt/artifacts/wheels-6efc471/.

## Reproduce
    ~/signal-bug-hunt/findings/opus-1/009-str-subclass-code-strings-drop-whole-stack/run.sh            # all versions
    ~/signal-bug-hunt/findings/opus-1/009-str-subclass-code-strings-drop-whole-stack/run.sh 3.12       # one version
(python:3.X-slim, no network, artifacts/harness capture server + decoder). repro.py runs three 1.5 s CPU
phases: same code compiled with a plain str filename, with a str-subclass filename, and with str-subclass
co_name/co_qualname.

## Observed (3.12 CTimer, decoded totals; every version/timer looks the same)
    3000000000  66.8%  [dropped: resolve_error] (:0)
    1490000000  33.2%  <module> (/w/repro.py:32) ; run_plain_filename (/w/repro.py:19) ; template_render (/srv/templates/page.html:3)
PySpy, same workload:
    1410000000  35.5%  <module> (/w/repro.py:32) ; run_plain_filename (/w/repro.py:19) ; template_render (/srv/templates/page.html:3)
    1320000000  33.2%  <module> (/w/repro.py:34) ; run_subclass_name (/w/repro.py:29)
    1240000000  31.2%  <module> (/w/repro.py:33) ; run_subclass_filename (/w/repro.py:14)
## Expected
    <module> (/w/repro.py:33) ; run_subclass_filename (/w/repro.py:14) ; template_render (/srv/templates/page.html:3)  ~33%
    <module> (/w/repro.py:34) ; run_subclass_name (/w/repro.py:29) ; named (/w/repro.py:23)                       ~33%
    (plus the plain-filename stack ~33%); at minimum the caller frames as PySpy does.
Reproduced 10/10 (5 versions x 2 timers), 1 run each. Also in the gt.py matrix (str_subclass_filename/name) on every run.

## Root cause
rust/crates/python-resolve/src/strings.rs:15 `check_type(address, T::string())` requires ob_type == &PyUnicode_Type
exactly (lib.rs:143-147 check_type); a str subclass has ob_type = the subclass, so read() returns
Error::ObjectType, and Resolver::resolve_stack (lib.rs:103-137) discards the entire stack on any frame error
(METRICS.resolve_error). Hypothesis: the subclass object's PyUnicode layout is still readable (CPython subclass instances
are non-compact PyUnicodeObject with data pointer, which strings.rs already supports), so accepting
Py_TPFLAGS_UNICODE_SUBCLASS types or falling back to a placeholder name/file for just that frame would keep the stack.
Related, documented: names > 4096 chars (strings.rs:6 MAX_STRING_CHARS) also drop the whole stack.

## Coordinator verification (opus-1)

Re-ran run.sh 3.14 at ~04:00Z: CTimer and ITimer put 66.6-66.7% of weight (both str-subclass phases) into [dropped: resolve_error]; only the plain-filename stack survives; PySpy keeps the caller stacks of both subclass phases. Reproduced 1/1 by coordinator (subagent 10/10). Low severity: str-subclass co_filename/co_name is rare (template engines / code generators).

Commit tested: main 6efc471 (wheels ~/signal-bug-hunt/artifacts/wheels-6efc471). Reproducer scripts: ~/signal-bug-hunt/findings/opus-1/009-str-subclass-code-strings-drop-whole-stack/.
