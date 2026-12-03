# 003 ITimer: os.execv after configure() kills the new program with SIGPROF ("Profiling timer expired")

Severity: crash (the replaced process is killed, exit status 128+27=155). Python 3.10, 3.11, 3.12, 3.13, 3.14, timer ITimer
(ITimer is the default signal_timer on every non-Linux platform, python/pyroscope/__init__.py:40, so on macOS it is
the default configuration). CTimer is not affected. Commit tested: main 6efc471, manylinux wheels
~/signal-bug-hunt/artifacts/wheels-6efc471.

## Reproduction

    D=~/signal-bug-hunt/work/codex-2/sigapp/003-itimer-execv-kills-new-program-with-sigprof
    SCRIPT=execv.py $D/run.sh 3.12 signal-itimer python     # 3.10 / 3.11 / 3.13 / 3.14: change first argument
    SCRIPT=execv.py $D/run.sh 3.12 signal-itimer sh
    SCRIPT=execv.py $D/run.sh 3.12 signal-ctimer python     # control
    SCRIPT=execv.py $D/run.sh 3.12 none python              # control
    SCRIPT=execv.py $D/run.sh 3.12 pyspy python             # control: default PySpy backend -> child finished OK, rc=0
    SCRIPT=execv.py EXTRA="-e SHUTDOWN_FIRST=1" $D/run.sh 3.12 signal-itimer python   # control: shutdown() first

run.sh: docker python:3.X-slim, --network none, installs the wheel, runs execv.py PROFILER TARGET. The script calls
pyroscope.configure(cpu_implementation=Signal, signal_timer=ITimer, sample_rate=100), burns 0.3 s, then replaces
itself with os.execv: either a plain "python -c" that burns 1 s CPU without importing pyroscope, or /bin/sh running a
busy loop. This is the common restart-in-place pattern (os.execv(sys.executable, sys.argv)), and also what
launcher/wrapper scripts do when they configure profiling and then exec the real program.

## Observed

    none python           -> child finished OK, rc=0
    none sh               -> sh child finished OK, rc=0
    signal-ctimer python  -> child finished OK, rc=0
    signal-ctimer sh      -> sh child finished OK, rc=0
    signal-itimer python  -> "Profiling timer expired", rc=155
    signal-itimer sh      -> "Profiling timer expired", rc=155
    signal-itimer + pyroscope.shutdown() before execv -> child finished OK, rc=0

ITimer crash reproduced 11/11 runs (incl. 3 restart_self.py runs) (3.12 x4 incl. sh target, 3.10, 3.11, 3.13, 3.14). Expected: the exec'd program runs
normally, as it does with no profiler, with CTimer and with PySpy (PySpy uses no signals or timers).

Restart-self variant (restart_self.py): generation 0 configures ITimer and does
os.execv(sys.executable, [sys.executable, sys.argv[0], ...]); generation 1 configures pyroscope right after import.
The new interpreter dies during startup, before it reaches configure():

    SCRIPT=restart_self.py $D/run.sh 3.12 itimer   -> "generation 0 configured", then Profiling timer expired, rc=155 (3/3)
    SCRIPT=restart_self.py $D/run.sh 3.12 ctimer   -> generation 1 configured, generation 1 finished OK, rc=0 (3/3)

So reconfiguring pyroscope in the new image cannot protect against it: interpreter startup uses more than one
10 ms period of CPU before any Python code runs.

## Root cause

setitimer(ITIMER_PROF) (rust/crates/signal-timer/src/itimer.rs:34) arms a process interval timer, and interval timers
are preserved across execve(2), while the handled SIGPROF disposition is reset to SIG_DFL (default action: terminate).
So the new image gets SIGPROF after 10 ms of CPU and dies. Nothing disarms the timer before exec: the disarm is in the
Drop impl (itimer.rs:4 "Disarmed on drop"), which only runs on shutdown(); os.execv does not run atexit handlers or
destructors. CTimer uses timer_create timers, which execve deletes, so it is immune. fork() children are not
affected either (fork does not inherit interval timers), so this is specific to exec without fork.
Possible fix directions (there is no atfork-style hook for exec): wrap
os.exec* / os.posix_spawn in the Python SDK to disarm first, or document that ITimer users must call shutdown()
before exec.
