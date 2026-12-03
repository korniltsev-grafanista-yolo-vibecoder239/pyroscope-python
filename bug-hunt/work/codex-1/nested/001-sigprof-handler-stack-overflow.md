# 001 SIGPROF handler's 4 KiB on-stack frame buffer overflows threads near their stack limit (SIGSEGV only with the Signal profiler)

Severity: crash (low/medium: needs a thread within ~4-5 KiB of its stack limit; deterministic once there)
Affected: CPython 3.10, 3.11, 3.12, 3.13 (release manylinux wheels), both SignalTimer.ITimer and SignalTimer.CTimer.
Not reproduced on 3.14 (CPython 3.14 raises RecursionError based on the real stack pointer with a 16 KiB+ margin; 56/64/128 KiB threads recursing to RecursionError, 4x8 s per config, no crash).
Commit tested: main 6efc471, wheels ~/signal-bug-hunt/artifacts/wheels-6efc471 (release), images python:3.1X.*-slim.

## Reproducer
001-sigprof-handler-stack-overflow/run.sh [PYVER] [STACK_KB] [DEPTHS]   (stack.py next to it)

Two threads with threading.stack_size(64 KiB) repeatedly repr() a fixed-depth chain of objects whose __repr__ is Python code
(C recursion: PyObject_Repr -> _PyEval_EvalFrameDefault -> ...), ~650 B of C stack per level on 3.12. For each depth, 3 runs of
- base: no profiler, CPython's own SIGPROF C handler driven by setitimer(ITIMER_PROF) at 10 kHz (the same kernel signal-frame cost as any signal),
- itimer / ctimer: pyroscope.configure(cpu_implementation=Signal, signal_timer=ITimer|CTimer, sample_rate=10000, server_address unreachable).
Exit code 139 = SIGSEGV. Total for the bug band (base passes, profiler crashes): 3.10 30/30, 3.11 18/18 (+3/6 at the edge), 3.12 36/36, 3.13 18/18 runs crashed. Commands used:
  run.sh 3.12 64 "91 90 89 88 87 86 85 84 83 82 81 80"
  run.sh 3.13 64 "100 96 92 90 88 86 84 82 80"
  run.sh 3.10 64 "69 68 67 66 65 64 63 62 61 60 59 58"
  run.sh 3.11 64 "103 101 99 97 95 93 91 89 87"

## Observed (3/3 runs per cell, every cell deterministic)
3.12: depth 87-91 all crash (too deep even for a plain signal); depth 81-86 base=0, itimer=139, ctimer=139; depth <= 80 all pass.
3.13: depth 90+ all crash; depth 84-88 base=0, itimer=139, ctimer=139; depth <= 82 all pass.
3.11: depth 99+ all crash; depth 93-97 base=0, itimer=139, ctimer=139; depth 91 base=0, prof crashes 3/6; depth <= 89 all pass.
3.10: depth 67+ all crash; depth 62-66 base=0, itimer=139, ctimer=139; depth 61 base=0 itimer=0 ctimer=139; depth <= 60 all pass.
Without any signal (NOPROF=1, no BASELINE_SIG) 3.12 passes up to depth 91.

gdb (3.12, depth 84, ITimer, THREADS=1):
  Thread 6 "python" received signal SIGSEGV
  #0 pyroscope_python_unwind::handler () from _native.cpython-312-x86_64-linux-gnu.so
  #1 _native::signal_sampler::signal_handler ()
  #2 <signal handler called>
  #3 ?? libpython3.12  #4 _PyEval_EvalFrameDefault  #5 PyObject_CallOneArg ... PyObject_Repr ...
  => handler+12: movq $0x0,(%rsp)   (stack probe right after sub $0x1000,%rsp, hits the thread's guard page)

Expected: a sampling signal costs about what any signal costs (the kernel frame); a thread that survives a plain SIGPROF handler at a
given stack depth should survive the profiler's handler too. Measured extra cost: 6 levels (3.12: 87 vs 81) * ~650 B = ~4 KiB.

## Root cause
rust/crates/python-unwind/src/lib.rs:105 `let mut frames = [Frame::default(); MAX_FRAMES];` puts 256 * 16 B = 4 KiB on the interrupted
thread's stack (disassembly of the cp314 release .so: handler does push x3; sub $0x1000,%rsp; sub $0x10,%rsp; memset; plus signal_handler's
0x50 + 5 pushes and unwind_thread's frame). The SIGPROF handler is installed without SA_ONSTACK (rust/crates/signal-timer/src/lib.rs:45), so this
runs on whatever stack the thread was using, on top of the kernel signal frame (AT_MINSIGSTKSZ=3376 on this host). The TODO on line 104 already
notes the buffer. A guard-page hit inside the handler is a real SIGSEGV that kindasafe passes to the previous handler (SIG_DFL), so the process dies.
Possible fixes (not verified): write frames straight into the ring slot instead of a stack buffer, or a per-thread/static scratch buffer guarded
by the ring producer try-lock, or a smaller on-stack chunk.

Not a contract violation per AGENTS.md: the app does not touch SIGSEGV/SIGBUS or signal masks.
