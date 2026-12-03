# Hunter codex-2 (codex)

Your name: codex-2. Findings dir: ~/signal-bug-hunt/findings/codex-2/. Status file: ~/signal-bug-hunt/status/codex-2.md.
Read ~/signal-bug-hunt/BRIEF.md first (shared rules, environment, spawning, reporting).

## Your focus area (other teams cover the rest; stray outside only after exhausting it)

Lifecycle and process-level behavior of the signal profiler: configure/start, shutdown, restart (stop then configure again),
multiple configure calls, os.fork (with and without exec, fork in a thread, fork while sampling, multiprocessing fork/spawn/forkserver),
atexit, interpreter finalization, threads created before/after configure (thread hooks), threads started via _thread and C,
subinterpreters (3.12+ _interpreters / interpreters module), daemon threads at exit, apps that install their own SIGPROF/SIGALRM
handlers or use setitimer/timer_create themselves, faulthandler enabled before configure, signal.pthread_sigmask usage that is NOT
SIGSEGV/SIGBUS (e.g. blocking SIGPROF), EINTR fallout in the app (syscalls interrupted by SIGPROF, e.g. sleep/select/read/subprocess),
CTimer vs ITimer differences, profiler silently producing nothing after some lifecycle step (missing profiles), hangs/deadlocks at exit.
Cover 3.10-3.14.
