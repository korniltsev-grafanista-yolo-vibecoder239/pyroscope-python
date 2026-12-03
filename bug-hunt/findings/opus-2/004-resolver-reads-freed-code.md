# 004 Deferred resolver reads freed code objects: ASAN heap-use-after-free, and 70-87% of CPU in short-lived code (imports, exec) misattributed in release builds

Severity: ASAN (heap-use-after-free, process aborts under the ASAN build) + wrong-profile (release build attributes samples
to functions that were never on that stack).
Affected: CPython 3.14 tested (ASAN image and python:3.14.10-slim release); CTimer and ITimer. Mechanism is version independent.
Commit tested: 6efc471 (main).

NOTE for coordinator: python-resolve crate docs say "torn reads or address reuse can still misattribute a sample" and
AGENTS.md says "fault recovery does not guarantee object identity". So the release-build misattribution is a
*documented limitation*; the ASAN report is the direct consequence of the design (resolution is deferred, code objects are
not kept alive). It is still the first thing any ASAN run with dynamic code hits, and asan.md says ASAN jobs must have
no reports. Decide whether to file as a bug or as "known limitation, make ASAN runs tolerate it/keep code alive".

## Reproducer

Files: 004-resolver-reads-freed-code/{repro.py,pprofsink.py,run.sh}. Each of 4 threads runs a long-lived worker_k that
exec()s a fresh module defining dyn_<k>_<i>(n), calls it (CPU loop), and drops it (code object freed).

    cd 004-resolver-reads-freed-code
    ./run.sh asan CTimer      # image pyroscope-python-asan:3.14, wheel artifacts/asan-3.14 (ASAN_OPTIONS=detect_leaks=0:handle_segv=0:handle_sigbus=0)
    ./run.sh asan ITimer
    ./run.sh release CTimer   # image python:3.14.10-slim, wheel artifacts/wheels-6efc471 (manylinux cp314)

Defaults: SECS=10 NTHREADS=4 SAMPLE_RATE=1000, docker --cpus=4. Sink: in-container HTTP server, pushes decoded locally
(pure-python pprof decoder), complete root->leaf stacks compared.

## Observed

ASAN (3/3 CTimer runs, 1/1 ITimer run; aborts within seconds):

    ERROR: AddressSanitizer: heap-use-after-free on address 0x7a7195a65c48 ...
    READ of size 8 ... thread T2
        #0 in <pyroscope_python_resolve::Resolver<PYO3Types>>::resolve_stack
        #1 in std::sys::backtrace::__rust_begin_short_backtrace::<<_native::signal_backend::Signal>::new::{closure#1}, ()>
    0x... is located 8 bytes inside of 264-byte region          (8 = ob_type of a PyCodeObject: check_type())
    freed by thread T5 here:  free <- _Py_Dealloc <- func_dealloc (funcobject.c:1271) <- dictkeys_decref ... gc delete_garbage
    previously allocated by thread T8 here: malloc <- _PyObject_NewVar <- _PyCode_New (codeobject.c:748) <- makecode <- _PyAST_Compile

Release build, CTimer, 10 s, total 10.13 s sampled: 0.26% of weight on impossible stacks, e.g.

    MISATTRIBUTED 3000000 Thread._bootstrap;Thread._bootstrap_inner;Thread.run;worker_0;dyn_3_10132
    MISATTRIBUTED 2000000 Thread._bootstrap;Thread._bootstrap_inner;Thread.run;worker_1;dyn_0_1008
    MISATTRIBUTED 2000000 Thread._bootstrap;Thread._bootstrap_inner;Thread.run;worker_3;dyn_0_7625
    (dyn_3_* is only ever called by worker_3)  + 0.21% [dropped: resolve_error]

A more natural workload (stress/stress.py codechurn: eval('lambda n: sum(j*j for j in range(n))') per iteration) gave in the release
build 3.1% of total weight on the inverted stack `worker;<lambda>.<locals>.<genexpr>;<lambda>` (genexpr is the callee of sum()
inside the lambda, never its caller), 2.2% on `worker;<lambda>.<locals>.<genexpr>` (lambda frame missing), and 3.8% resolve_error drops.

Expected: no ASAN report; samples attributed only to functions on the sampled stack (or dropped).

## Root cause

rust/crates/python-unwind/src/lib.rs:94-127 (handler/record_stack) records only raw code-object addresses (Frame{code,instr})
into the ring buffer; rust/src/signal_backend.rs:44-55 drains them every 10 ms (max 64 stacks per wakeup,
rust/src/signal_sampler.rs:60 MAX_DRAIN_STACKS) and rust/crates/python-resolve/src/lib.rs:105-140 (resolve_stack) then reads
co_qualname/co_filename/co_linetable of each address. Nothing keeps the code objects alive between sample and
resolution, so a code object freed in that window is read after free (ASAN), and if its memory is reused by another code
object, type checks pass and the sample is attributed to the new object's name (release builds). Under load the drain
backlog (64 stacks/10 ms = 6400 stacks/s ceiling) widens the window.

## Coordinator verification (opus-2, 2026-12-03T03:57Z)
- ./run.sh asan CTimer (pyroscope-python-asan:3.14, artifacts/asan-3.14): reproduced 1/1, heap-use-after-free READ of size 8
  in Resolver::resolve_stack on the Signal sampler thread (verify/asan-ctimer.log).
- IMAGE=python:3.12.16-slim ./run.sh release CTimer (manylinux cp312 wheel of 6efc471): reproduced 1/1 on a second
  version, RESULT misattributed_ns=62000000, e.g. worker_3;dyn_1_870 (dyn_1_* is only called by worker_1) (verify/release-ctimer.log).
Classification note: AGENTS.md says resolution "does not guarantee object identity", so occasional misattribution is a
known design limitation; but asan.md requires ASAN jobs to be report-free, and any dynamic-code workload (exec/eval/lambda
churn) hits this within seconds under ASAN, plus a few percent of misattributed weight in release builds. Filed so the
global coordinator can decide between bug and documented limitation.

## Second, more natural reproducer: module imports (from sub-hunter opus-2-envmatrix, same root cause)
Full report: 004-resolver-reads-freed-code/imports-repro/REPORT-envmatrix.md. Reproducer:

    004-resolver-reads-freed-code/imports-repro/run.sh   # PYVERS="3.10 3.11 3.12 3.13 3.14" TIMERS="CTimer ITimer" SCENARIOS="exec import"

300 generated modules each spend 5 ms of CPU at import time in <module> -> outer_i -> spin_i. Release wheels, python:3.1x-slim.
Share of spin_i CPU under a WRONG parent (sample_rate 100): 55-87% on every version 3.10-3.14, both timers, both
scenarios (23/23 runs by the sub-hunter); PySpy baseline 0.0-0.6%. Typical wrong stack (3.14 import):
    _call_with_frames_removed@<frozen importlib._bootstrap>:491 ; spin_68@gen_mod_68.py:5 ; outer_67@gen_mod_67.py:7 ; spin_67@gen_mod_67.py:4
i.e. the <module> frame of gen_mod_67 is reported as a function of the NEXT module, whose code object reuses the freed
address. On 3.10 an extra ~30% is dropped as [dropped: resolve_error].
Coordinator verification: PYVERS=3.13 TIMERS=CTimer SCENARIOS=import run.sh -> 1500 ms in spin_i, 340 ms correct,
1160 ms (77.3%) under a wrong parent (imports-repro/run-output-verify-3.13.txt). Reproduced 1/1.
Impact: CPU in module-level code during application startup / lazy imports and in exec/eval generated code is charged to
unrelated functions in unrelated files. Root cause: resolver identity check is only the object type
(rust/crates/python-resolve/src/lib.rs:107 check_type), resolution delayed up to 10 ms+ (rust/src/signal_backend.rs:52-60).

## Third independent reproducer (sub-hunter opus-2-load, same root cause; not separately re-run by the coordinator)
004-resolver-reads-freed-code/reuse-repro/ (REPORT-load.md): hot threads exec+run+drop functions, cold threads exec
never-called functions that reuse the freed memory; 1-4% of hot-code samples (2.6% under GIL-free load) are attributed to
never-called cold_* functions on 3.10, 3.12, 3.14.
