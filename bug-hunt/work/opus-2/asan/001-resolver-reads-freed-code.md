# 001 Deferred resolver reads freed code objects: ASAN heap-use-after-free, and misattributed stacks in release builds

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

Files: 001-resolver-reads-freed-code/{repro.py,pprofsink.py,run.sh}. Each of 4 threads runs a long-lived worker_k that
exec()s a fresh module defining dyn_<k>_<i>(n), calls it (CPU loop), and drops it (code object freed).

    cd 001-resolver-reads-freed-code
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

## Variant: subinterpreters (3.14 concurrent.interpreters), same root cause

    cd /home/user/signal-bug-hunt/work/opus-2/asan
    SIGNAL_TIMER=CTimer stress/run.sh subinterp 8          # ASAN abort: heap-use-after-free in Resolver::resolve_stack (1/1)
    SIGNAL_TIMER=CTimer stress/run.sh subinterp_threads 8  # same (1/1)
    ASAN_EXTRA=":halt_on_error=0:suppress_equal_pcs=0" SIGNAL_TIMER=ITimer stress/run.sh subinterp 6

With halt_on_error=0 a 6 s run produced 1906 (CTimer) / 7785 (ITimer) ASAN reports: heap-use-after-free and
heap-buffer-overflow at lines::v3_11::line_number (READ size 1), Resolver::resolve_stack, strings::read, lines::resolve,
kindasafe::slice. The heap-buffer-overflow reports are wild reads through pointers/lengths taken from freed code objects
(e.g. "located 100 bytes after 36-byte region ... freed by thread T0"), i.e. follow-on effects of the same stale read.
Every subinterpreter close frees all of its code objects, so samples taken shortly before interp.close() are resolved
against freed memory. In the release build (python:3.14.10-slim) the same scenario gave 22.5% of weight as
[dropped: resolve_error] and 8.7% as a sample with an EMPTY stack (no frames at all) — see notes.md.
No ASAN report occurred in any scenario where code objects stay alive (threads, churn, restart, deep recursion,
generators, asyncio, exceptions, gc, callbacks, python signal handlers, fork; both timers).

## Cross-version results

Release builds, ./run.sh release CTimer with IMAGE=python:3.X-slim (manylinux wheels from artifacts/wheels-6efc471):
    3.14.10: misattributed 0.26% (and 0.19% ITimer)     3.12.16: 0.69%     3.10.22: 1.30%   (1 run each, all reproduced)
ASAN builds (stress/stress.py codechurn via batch-asan.sh): heap-use-after-free in Resolver::resolve_stack on
    3.14, 3.13, 3.12 CTimer+ITimer and 3.10 CTimer (logs/batch*.txt, logs/asan-3.1x-codechurn-*.log): 7/7 runs abort with UAF.

## Variant without exec() in user code (stdlib namedtuple / dataclasses.make_dataclass churn)

    cd 001-resolver-reads-freed-code
    docker run --rm --cpus=4 --ulimit nofile=65536:65536 -e ASAN_OPTIONS=detect_leaks=0:handle_segv=0:handle_sigbus=0 \
      -v $PWD:/repro:ro -v /home/user/signal-bug-hunt/artifacts/asan-3.14:/wheels:ro pyroscope-python-asan:3.14 \
      sh -c 'python -m pip install -q --no-index --find-links /wheels pyroscope-io; python /repro/repro_stdlib.py'
    (docker via the usual sudo setpriv wrapper)

Observed (1/1, log asan-stdlib.log): heap-use-after-free READ of size 8 in Resolver::resolve_stack; freed by func_dealloc;
allocated by _PyCode_New <- builtin_exec (called from collections.namedtuple / dataclasses). So per-call dynamic classes
(namedtuple, make_dataclass, pydantic.create_model, template engines, ORMs) are enough to trigger it.
