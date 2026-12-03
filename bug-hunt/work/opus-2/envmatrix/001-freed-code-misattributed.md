# 001 Signal profiler attributes module-level CPU to the wrong function/file when the frame's code object is freed before deferred resolution (imports, exec)

Severity: wrong-profile (silent: wrong function name, wrong file and/or line 0, no [dropped] marker; plus extra resolve_error drops on 3.10).
Affected: Signal implementation, both SignalTimer.CTimer and SignalTimer.ITimer, CPython 3.10, 3.11, 3.12, 3.13, 3.14
(official docker python:3.1x-slim images, python-build-standalone, and python:3.12/3.14-alpine with the musllinux wheel:
import scenario 73.2% / 78.0% wrong). PySpy baseline is correct on the same workload.
Commit tested: main 6efc471. Wheels: /home/user/signal-bug-hunt/artifacts/pyroscope_io-1.4.0-cp31X-cp31X-manylinux2014_x86_64.manylinux_2_17_x86_64.whl
(opus-2-load build of 6efc471).

## Reproducer

    /home/user/signal-bug-hunt/work/opus-2/envmatrix/001-freed-code-misattributed/run.sh
    # options: PYVERS="3.10 3.11 3.12 3.13 3.14" TIMERS="CTimer ITimer" SCENARIOS="exec import" N=300 SPIN=0.005 IMPL=default(PySpy baseline)

run.sh starts a local ingest server (ingest.py, saves raw push bodies), runs repro.py in python:3.1x-slim with
--network host, then check.py decodes the pprof (pprofdec.py, pure python) and checks complete stacks.

repro.py, scenario "import": writes 300 modules gen_mod_<i>.py, each

    1 import time
    2 def spin_<i>(deadline):
    3     x = 0
    4     while time.monotonic() < deadline:
    5         x += 1
    6 def outer_<i>(deadline):
    7     spin_<i>(deadline)
    8 outer_<i>(time.monotonic() + 0.005)

and imports them one after another (5 ms of CPU per module at import time, as module-level startup code does).
Scenario "exec": same source run through exec(compile(src, "<gen_i>", "exec"), {}).
In both, the <module> code object is freed right after the import/exec returns, while spin_<i>/outer_<i> code
stays alive (referenced from the module globals).

Expected for every sample whose leaf is spin_<i>: the stack ends with
`<module>@F_i:8 ; outer_<i>@F_i:7 ; spin_<i>@F_i:4|5` (F_i = gen_mod_<i>.py or <gen_i>), preceded by the
importlib frames / repro.py <module>. Tolerance: check.py fails if more than 1% of that weight has any other parent.

## Observed (run-output-matrix.txt, sample_rate 100, N=300, SPIN=5 ms; share of spin_<i> CPU under a WRONG parent)

    version  exec/CTimer  import/CTimer  exec/ITimer  import/ITimer
    3.10     55.0%        83.2%          66.2%        77.5%
    3.11     75.2%        82.4%          83.5%        72.2%
    3.12     87.0%        70.6%          68.8%        75.3%
    3.13     72.5%        73.2%          73.6%        78.4%
    3.14     73.0%        74.5%          73.1%        79.5%
    PySpy baseline (IMPL=default, 3.14 and 3.10): 0.0-0.6% (run-output-pyspy-baseline.txt; the only PySpy misses are
    odd line numbers on the right function and file)
    3 further repeats import/3.14/CTimer: 72.8%, 83.3%, 68.5% (run-output-repeat.txt). Reproduced in every run (23/23).

Typical wrong stacks (decoded, leaf last):

    3.14 import: _call_with_frames_removed@<frozen importlib._bootstrap>:491 ; spin_68@gen_mod_68.py:5 ; outer_67@gen_mod_67.py:7 ; spin_67@gen_mod_67.py:4
    3.14 import: _call_with_frames_removed@<frozen importlib._bootstrap>:491 ; <module>@gen_mod_15.py:0 ; outer_15@gen_mod_15.py:7 ; spin_15@gen_mod_15.py:5
    3.10 exec:   <module>@repro.py:34 ; spin_10@<gen_10>:4 ; outer_9@<gen_9>:7 ; spin_9@<gen_9>:4
    3.12 exec:   <module>@repro.py:34 ; <module>@<gen_65>:8 ; outer_64@<gen_64>:7 ; spin_64@<gen_64>:4
    3.13 import: _call_with_frames_removed@... ; <module>@gen_mod_206.py:8 ; outer_204@gen_mod_204.py:7 ; spin_204@gen_mod_204.py:5

The module frame of gen_mod_67 is reported as function spin_68 in file gen_mod_68.py (a function of the NEXT module,
which did not even exist when the sample was taken), or as another module's <module>, or with line 0. On 3.10 an
extra ~30% of the samples in the exec scenario is dropped as `[dropped: resolve_error]`.
The share of wrong samples shrinks with longer-lived code (pbs 3.14, exec scenario: 90% at 2 ms per exec, 76% at 5 ms,
10.5% at 50 ms), which matches the resolution delay: the profile is wrong for roughly the last 10 ms of every
short-lived code object's execution.

## Root cause (confirmed by the KEEP=1 causal check below; the file:line references are from reading the code)

- The signal handler records only the raw PyCodeObject address and instruction pointer per frame
  (rust/crates/python-unwind/src/lib.rs:240 `Frame { code: executable, instr }`).
- Names, files and lines are resolved later on the sampler thread, which wakes every 10 ms and drains at most
  64 stacks per wakeup (rust/src/signal_backend.rs:52-60, rust/src/signal_sampler.rs:63/149).
- By then the module's code object has been freed (import/exec finished), and the next import/exec allocates its
  new code objects at the same address. The resolver's only identity check is the object's type
  (rust/crates/python-resolve/src/lib.rs:107 `check_type(frame.code, T::code())`, test
  rust/crates/python-resolve/src/tests.rs:195 covers reuse "for another type" only), so a different code object at
  the same address passes and its co_qualname/co_filename/linetable are used (lib.rs:109-121). When the memory is
  reused by a non-code object the stack is dropped as resolve_error (the 3.10 drops).
- PySpy reads the names and lines at sample time, while the code object is still alive, so it does not show this.
- (Example line numbers like repro.py:34 come from the matrix run; repro.py gained the KEEP option afterwards, so
  the exec call line now differs. check.py does not depend on that line.)

Realistic impact: CPU spent in module-level code during imports (application startup, plugin loading, lazily
imported modules), and in exec/eval-generated code (templating engines, dataclass/namedtuple-style codegen,
notebook cells), is charged to unrelated functions in unrelated files.

## Expected

Each sample attributed to the code that was running when it was taken (as PySpy does), or the sample dropped with a
visible [dropped: ...] reason when the code object can no longer be identified, never silently renamed.

## Note on AGENTS.md

AGENTS.md says deferred resolution must "treat copied bytes as untrusted; fault recovery does not guarantee object
identity or a coherent snapshot". That covers memory safety. It does not make silently wrong names acceptable: the
resolver already tries to reject reused addresses (type check, tests.rs:195), and a re-read with a matching type is
taken as valid here. No SDK precondition is violated by this workload (plain imports / exec, default handlers).
Not a duplicate of opus-1-resolve's freed-code check (freed.py), which found no misattribution: there the freed
function's code was the leaf and nothing re-allocated a code object at its address before the drain. Here the freed
code object is a parent frame (<module>) and the very next import/exec allocates code objects of the same size.

## Realistic variant: re-importing real stdlib modules (host, python-build-standalone 3.12.16 / 3.14.10, manylinux wheel)

    cd 001-freed-code-misattributed
    # needs an ingest server: python3 ingest.py 4041 /some/dir &   then:
    SERVER=http://127.0.0.1:4041 RUN_ID=x IMPL=Signal <venv>/bin/python stdlib_imports.py ; python3 check_imports.py /some/dir x
    (IMPL=default for the PySpy baseline)

stdlib_imports.py imports 28 pure-Python stdlib modules (argparse, email.message, http.client, unittest, tarfile, ...)
for 8 s, removing them from sys.modules after every round. check_imports.py checks one invariant: the frame directly
below importlib's `_call_with_frames_removed` (called from exec_module) must be the imported module's `<module>` frame.

    3.12 Signal/CTimer: 3.8% of module-exec weight violates it, e.g. list2cmdline@subprocess.py:608,
         _encode@http/client.py:180, _parsedate_tz@email/_parseaddr.py:82, <module>@turtle.py:0
    3.14 Signal/CTimer: 11.9%, e.g. _Stream.close@tarfile.py:505, EntryPoint.load@importlib/metadata/__init__.py:178,
         ZipExtFile.tell@zipfile/__init__.py:1318, <module>@xml/dom/minidom.py:0
    PySpy baseline: 3.12 0.1% (one <module>:0 sample), 3.14 0.0%

## Leaf frames are affected much less (leaf_exec.py / check_leaf.py)

When the freed code object is the leaf (snippets that spin at module level, exec'd 300 times, 5 ms each, i%7 blank
lines so every snippet's loop line is distinct), 0.7-1.3% of samples get a wrong line (line 0 or another snippet's
line), pbs 3.10/3.12/3.14 CTimer. The large effect (55-87%) is on parent frames, presumably because the next
compile/import allocates several code objects and reuses the freed parent's slot before the 10 ms drain.
(Hypothesis for the difference; the measured numbers are what is reported.)

## Causal check: keeping the code objects alive removes the error (run-output-keep-causal.txt)

    KEEP=1 PYVERS="3.10 3.14" SCENARIOS=exec ./run.sh     # repro.py keeps a reference to every compiled module code object

    KEEP=0  3.10: WRONG 55.6%, other stacks 520 ms ([dropped: resolve_error])   3.14: WRONG 66.7%
    KEEP=1  3.10: WRONG  0.0%, other stacks  50 ms                              3.14: WRONG  0.0%

Same workload and same CPU; the only difference is that the module code objects are not freed. So the misattribution
and the 3.10 resolve_error drops come from resolving code objects after they were freed and their memory reused
(confirmed, no longer only a hypothesis).
