<!-- codex-2 finding 003-itimer-eintr-in-idle-threads, promoted from ~/signal-bug-hunt/work/codex-2 (subagent report FINDING.md in the directory of the same name) -->

# 002 ITimer: when any thread blocks SIGPROF, idle threads get SIGPROF and their C-level blocking calls fail with EINTR

Severity: app-visible behaviour change (EINTR errors in C code / ctypes / C extensions that do not retry). Tested on
3.10, 3.12, 3.14, ITimer. Same kernel mechanism as known finding opus-1/013 (ITimer charges a SIGPROF-blocking thread's CPU to an
idle thread) but a different symptom: the application's sleeping threads are interrupted. CTimer is not affected.
Commit tested: main 6efc471, wheel ~/signal-bug-hunt/artifacts/wheels-6efc471 cp312.

## Reproduction

    D=~/signal-bug-hunt/work/codex-2/sigapp/002-itimer-eintr-in-idle-threads
    for p in none signal-ctimer signal-itimer; do SCRIPT=eintr_blocked_burner.py $D/run.sh 3.12 $p; done

(run.sh: docker python:3.12.16-slim, no network, installs the wheel, runs the script with argument PROFILER.)
A worker thread blocks SIGPROF and spins in Python; the main thread loops for 3 s over libc nanosleep(5 ms) and
poll(pipe, 5 ms) via ctypes. Sample rate 100 Hz.

## Observed (ITimer EINTR reproduced 4/4 runs: 3.12 x2, 3.10, 3.14; 20-40% of calls)

    none          {'nanosleep_ok': 119, 'poll_ok': 119}
    signal-ctimer {'nanosleep_ok': 126, 'poll_ok': 126}
    signal-itimer {'nanosleep_EINTR': 60, 'nanosleep_ok': 80, 'poll_EINTR': 53, 'poll_ok': 87}

Additional runs: 3.10 nanosleep_EINTR 29/127 poll_EINTR 27/127; 3.14 30/121, 25/121; 3.12 30/122, 25/122.

About 20-40% of the main thread's nanosleep and poll calls return -1/EINTR under ITimer. Python's own wrappers
(time.sleep, select, socket, Lock.acquire, queue.get, sigtimedwait) retry per PEP 475, but C extensions and
ctypes users that treat EINTR as an error (or as an early wake-up) change behaviour. SA_RESTART
(rust/crates/signal-timer/src/lib.rs:45) does not help: nanosleep/poll/select/epoll_wait and timed waits are never
restarted after a handler runs.

Note: without a SIGPROF-blocking thread I saw no EINTR at all, at 1000 Hz with 4 threads, both timers, for nanosleep,
poll, select, recv/accept with timeouts, queue/lock timeouts, sleep, sigtimedwait (see ../p4/eintr.py): on this kernel the
CPU-timer signal is generated on return to user mode of the running thread, so a sleeping thread is only hit when
the kernel reroutes a process-directed ITIMER_PROF signal away from a thread that blocks it.

## Root cause

ITIMER_PROF signals are process-directed. When the thread that consumed the tick blocks SIGPROF, complete_signal()
in the kernel picks another thread that does not block it, typically a sleeping one, and wakes it with
-EINTR. With ITimer, any thread that blocks SIGPROF (C libraries commonly block all signals in their own threads)
causes this. Likely fix direction: same as 013 (prefer CTimer, or document that ITimer requires that no thread
blocks SIGPROF).

## Coordinator verification (codex-2, 04:33Z)

Re-ran on 3.12 under host load: none 0/93 EINTR, signal-ctimer 0/67, signal-itimer nanosleep 3/78 EINTR and poll 10/78 EINTR.
Severity low: this is the kernel's ITIMER_PROF process-directed delivery and any setitimer-based profiler shows it;
same trigger (a thread blocking SIGPROF) as opus-1/013. Filed because the symptom (app-visible EINTR in non-retrying C
calls) differs; the global coordinator may merge it with opus-1/013.

## Broader variant: no signal masking needed, thread churn alone (added by subagent 04:50Z, verified by codex-2 04:52Z)

Reproducer: ~/signal-bug-hunt/findings/codex-2/003-itimer-eintr-in-idle-threads/repro_churn.sh [PYVER] (churn.py, pause_churn.py;
same docker/wheel setup as run.sh). Threads are started and exit continuously; no thread blocks SIGPROF. Coordinator rerun on 3.12:

    none          {'nanosleep_ok': 978}
    signal-ctimer {'nanosleep_ok': 984}
    signal-itimer {'nanosleep_EINTR': 1, 'nanosleep_ok': 969}          (100 Hz)
    1000Hz signal-itimer {'nanosleep_EINTR': 37, 'nanosleep_ok': 966}
    signal.pause(): none 3.002 s / ctimer 3.002 s (SIGALRM received) vs itimer 0.628 s, 0.346 s, 0.056 s (returned early, SIGALRM not received) 3/3

So under ITimer, signal.pause() returns early and non-retrying C sleeps/polls see EINTR in an ordinary app with thread churn,
not only with SIGPROF-blocking threads. Hypothesis: a process-directed SIGPROF generated for an exiting thread is rerouted
to a sleeping thread. CTimer is not affected. This raises 003 from "needs a masking thread" to "any app with thread churn" (still low-medium).
