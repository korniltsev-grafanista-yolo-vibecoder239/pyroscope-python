# codex-1-nested: signals landing inside other signal handlers, small stacks, faulthandler (crash hunt)

Read /home/user/signal-bug-hunt/briefs/codex-1-common.md first. Work dir: /home/user/signal-bug-hunt/work/codex-1/nested/

Goal: crash or ASAN-report the signal profiler when its SIGPROF handler (and kindasafe SIGSEGV/SIGBUS recovery) interacts with other signal activity
or constrained stacks, both timers, 3.10-3.14 (ASAN images 3.10/3.12/3.14 and release wheels).
Angles:
- small thread stacks: threading.stack_size(32768 / 65536 / 131072) threads doing deep-ish Python recursion while SIGPROF lands; how much stack does the handler use
  (frame buffers on stack?) - measure and try to overflow it. Also sigaltstack set by the app or by faulthandler (faulthandler uses an alt stack for SIGSEGV), and main thread near
  its stack limit (ulimit -s small, deep C recursion via json/pickle/repr of nested structures).
- SIGPROF interrupting a Python-level signal handler, SIGALRM-heavy apps (signal.setitimer(ITIMER_REAL, 0.0005, ...) with Python handlers), SIGUSR1 storms sent from another process,
  signal.pthread_kill between threads, signal.siginterrupt, signal.set_wakeup_fd.
- faulthandler.enable() before/after configure (contract: other handlers installed before init are allowed and must chain), faulthandler.dump_traceback_later at high frequency,
  faulthandler.register(SIGUSR1) storms. A C SIGSEGV handler installed via ctypes before configure that chains correctly.
- a kindasafe read faulting while another signal is being handled (nested fault recovery), SIGPROF arriving while kindasafe is recovering a fault on the same thread.
- signal handler async-signal-safety: read rust/src/signal_sampler.rs and kindasafe to find anything non-reentrant (allocation, locks, TLS lazy init on first signal in a new thread,
  errno clobbering) and build a Python workload that triggers it (e.g. errno clobbering visible as a spurious OSError / EINTR mishandling in syscalls interrupted by SIGPROF;
  TLS first-touch in a thread created by C).
Not in scope (already found / contract): foreign SIGPROF handlers or ITIMER_PROF from the app, replacing SIGSEGV/SIGBUS handlers after configure, blocking SIGSEGV/SIGBUS.
