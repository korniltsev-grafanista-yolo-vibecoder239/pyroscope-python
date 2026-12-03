<!-- codex-2 finding 006, promoted from work/codex-2/fork/003 (subagent codex-2-fork); consequence of codex-2/001 root cause, separate ASAN symptom -->

# 003 ASAN heap-use-after-free in the SIGPROF handler: a fork child of a running CTimer parent exits with daemon threads, and the leaked timers sample threads whose PyThreadState Py_FinalizeEx already freed

Severity: ASAN (heap-use-after-free READ in pyroscope_python_unwind::unwind_thread, inside the signal handler).
asan.md requires "no ASAN error reports". A release build reads freed heap through kindasafe and does not
crash in these runs. Hypothesis: it can publish garbage stacks, but the child never uploads anyway (see 001).
Python: 3.10 and 3.12 reproduced. Timer: CTimer. 3.14 got no report in 40 forks (one run).
Commit tested: main 6efc471, ASAN wheels ~/signal-bug-hunt/artifacts/asan-3.10 and asan-3.12, images pyroscope-python-asan:3.10/3.12.

This is a consequence of finding 001's root cause (the leaked parent session in the fork child), and it
shows separately as an ASAN report. Forking while pyroscope runs triggers a "fork is unsupported"
DeprecationWarning. Even so, nothing in the child can stop these timers: configure() and shutdown() both
fail (001).

## Scenario

asan_exit.py: the parent runs Signal CTimer at 1000 Hz with 2 busy threads and forks 40 times. Each
child starts 4 busy daemon threading.Threads and sleeps 50-130 ms. Because of 001, the parent's leaked
CTimer arms each of them. The child then calls sys.exit(0). Py_FinalizeEx frees the daemon threads'
PyThreadState (_PyThreadState_DeleteExcept) while those OS threads are still alive and about to exit in
take_gil. A pending or new SIGPROF on such a thread runs the unwinder on the freed tstate.

## Reproduce

    ~/signal-bug-hunt/work/codex-2/fork/003-asan-fork-child-exit-handler-reads-freed-tstate/repro.sh 3.12
    ~/signal-bug-hunt/work/codex-2/fork/003-asan-fork-child-exit-handler-reads-freed-tstate/repro.sh 3.10

repro.sh runs the 40-fork workload, then a no-fork control (asan_exit_nofork.py, 40 separate processes
with the same daemon-thread exit pattern). It uses ASAN_OPTIONS
detect_leaks=0:handle_segv=0:handle_sigbus=0:symbolize=0:log_path, then symbolizes in the image with
llvm-symbolizer. With symbolization on, the child exits before the report is written.

## Observed

    run-3.12.txt: fork: 3 ASAN reports; in signal handler (python_unwind): 3; in deferred resolver (known F1): 0
                  nofork: 2 ASAN reports; in signal handler (python_unwind): 0; in deferred resolver (known F1): 2
    run-3.10.txt: fork: 2 ASAN reports; in signal handler (python_unwind): 2
                  nofork: 1 ASAN report (truncated, different pc, not in the signal handler)

An earlier exploratory run gave 1/40 and 2/40 (3.12) and 4/40 and 8/40 (3.10) children with reports.
Stack from 3.12 (fully symbolized run):

    ERROR: AddressSanitizer: heap-use-after-free ... READ of size 8 ... thread T10
      #0 pyroscope_python_unwind::unwind_thread
      #1 pyroscope_python_unwind::handler
      #2 _native::signal_sampler::signal_handler
      ... pthread_exit / PyThread_exit_thread / take_gil / _Py_HandlePending / _PyEval_EvalFrameDefault / thread_run
    0x... is located 56 bytes inside of 288-byte region          (a PyThreadState)
    freed by thread T0 here:
      #1 free_threadstate  Python/pystate.c:1319
      #2 _PyThreadState_DeleteExcept  Python/pystate.c:1689
      #3 Py_FinalizeEx  Python/pylifecycle.c:1877
      #4 Py_Exit / handle_system_exit
    previously allocated by thread T0: alloc_threadstate / new_threadstate / thread_PyThread_start_new_thread

3.10 has the same frames: unwind_thread / handler / signal_handler / take_gil. The memory is a 280-byte
region freed by _PyThreadState_DeleteExcept / Py_FinalizeEx / Py_Exit.

## Expected

No ASAN report. The no-fork control shows the normal process is protected: rust/src/lib.rs:98 at_exit calls
drop_agent before Py_FinalizeEx, which stops the timers. Its only reports are the known resolver UAF (F1).

## Root cause (hypothesis, consistent with the stacks and the control)

- rust/src/lib.rs:48-58 at_fork_after_in_child leaks the agent and resets STATE. The child's at_exit
  drop_agent (lib.rs:98) therefore finds nothing to stop.
- The parent's SharedTimer stays in signal_backend.rs threads::TIMER (line 184) and keeps arming new child
  threads (001). Their per-thread CPU timers are still live during Py_FinalizeEx.
- python-unwind handler (rust/crates/python-unwind/src/lib.rs:103-110) walks current_thread_state(). For
  a daemon thread after _PyThreadState_DeleteExcept, the TLS tstate still points at freed memory.
  kindasafe recovers from faults but not from reads of freed, still-mapped heap. ASAN builds report these
  reads by design (asan.md "kindasafe reads").

## Coordinator verification (codex-2, 04:51Z)

Re-ran repro.sh 3.12 (ASAN image pyroscope-python-asan:3.12): 8/40 fork children produced heap-use-after-free reports,
all 8 with top frames unwind_thread / python_unwind::handler / signal_sampler::signal_handler; the no-fork control had
2 reports, both in the deferred resolver (known F1), 0 in the signal handler. Caveat for triage: the trigger is
fork-while-running, which the SDK warns is unsupported (DeprecationWarning), but per 001 the child has no way to stop
the leaked timers (configure() and shutdown() both fail to take ownership).
