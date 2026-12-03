<!-- codex-2 finding 004, found independently by subagents codex-2-exit (work/codex-2/exit/001) and codex-2-sigapp (work/codex-2/sigapp/003, copied in sigapp-variant/) -->

# ITimer: os.execv() while profiling kills the exec-ed program with SIGPROF ("Profiling timer expired")

Severity: crash (the new process image is terminated by the default SIGPROF action, exit status 155 = 128+27).
Affected: SignalTimer.ITimer, CPython 3.10, 3.11, 3.12, 3.13, 3.14 (all tested, Linux, release wheels of main 6efc471).
CTimer is not affected in these runs (POSIX timers are deleted by execve). PySpy is not affected (no signals).
Commit tested: main 6efc471.

## Reproduction (one command)

    ~/signal-bug-hunt/work/codex-2/exit/001-itimer-survives-execv-kills-new-program/run.sh 312   # or 310 311 313 314

run.sh starts docker image python:3.X-slim (local pinned tags), installs
~/signal-bug-hunt/artifacts/wheels-6efc471/pyroscope_io-1.4.0-cp3X-*.whl, and runs:
- execv_scen.py itimer: configure(Signal, ITimer, 100 Hz), burn ~0.1 s, then
  os.execv(sys.executable, [python, "-c", <1 s CPU loop; print OK>]) without calling shutdown() (self re-exec / restart pattern).
- execv_sh.py: same, but execs /bin/sh running a CPU loop (launcher-script pattern: Python wrapper execs the real program).
- execv_scen.py ctimer: control, same as the first with CTimer.

## Observed vs expected

Observed (3.12 and 3.14, identical on 3.10/3.11/3.13):

    bash: line 3:     9 Profiling timer expired python3 /r/execv_scen.py itimer
    execv_scen.py itimer: exit=155
    bash: line 4:    14 Profiling timer expired python3 /r/execv_sh.py
    execv_sh.py   itimer: exit=155
    exec-ed program finished OK
    execv_scen.py ctimer: exit=0

Expected: the exec-ed program runs to completion ("exec-ed program finished OK" / "exec-ed shell finished OK", exit 0),
as it does with CTimer, with PySpy, and without pyroscope.

Reproduced: 25/25 (5 runs x 5 Python versions) for the python re-exec, plus 2/2 for the /bin/sh exec (3.12, 3.14).
CTimer control: 0/120 failures (60 runs each at 1000 Hz and 10000 Hz, 3.12); hypothesis: exec deletes the POSIX timers and drops their still-queued signals.

## Root cause (verified against kernel semantics, code refs)

rust/crates/signal-timer/src/itimer.rs:10-17 arms setitimer(ITIMER_PROF). Per setitimer(2) on Linux, "interval timers are
preserved across execve(2)", while execve resets caught signal handlers to SIG_DFL; the default action of SIGPROF is to
terminate the process. So after os.execv/os.execl*/os.execvp the ITIMER_PROF keeps firing every 1/sample_rate of CPU time
in the new image, which has no SIGPROF handler, and the first tick (after ~10 ms CPU at 100 Hz) kills it. Nothing in the
SDK disarms the timer before exec (no os.register_at_exec equivalent exists; the atexit shutdown does not run on exec), and
README.md does not mention exec. fork children are not affected (ITIMER_PROF is not inherited across fork), so
subprocess.* (fork/vfork/posix_spawn + exec) is fine; only direct exec from the profiled process breaks.
Note: ITimer is the default signal_timer on non-Linux platforms (python/pyroscope/__init__.py:40). Hypothesis (untested): macOS, where ITimer is the only signal timer, behaves the same since BSD also preserves itimers across exec.

## Second independent report (codex-2-sigapp)

sigapp-variant/ (FINDING.md, execv.py, restart_self.py, run.sh): same failure, 8/8 on 3.10-3.14, including the
os.execv(sys.executable, sys.argv) self-restart pattern dying during interpreter startup 3/3 (CTimer 3/3 OK).

## Coordinator verification (codex-2, 04:42Z)

Re-ran run.sh 312 and 314: execv_scen.py itimer exit=155 "Profiling timer expired" 2/2, execv_sh.py itimer exit=155 2/2,
CTimer control exit=0 2/2.
