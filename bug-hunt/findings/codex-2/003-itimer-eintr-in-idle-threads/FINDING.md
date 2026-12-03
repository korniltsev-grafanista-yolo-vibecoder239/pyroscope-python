# 002 ITimer: SIGPROF is rerouted to sleeping threads (app SIGPROF masking, and plain thread churn), causing EINTR and early signal.pause() returns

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

## Variant without any app signal masking: thread churn (churn.py, pause_churn.py)

One command (about 3 minutes; default 3.12, pass 3.10 / 3.14 as argument):

    ~/signal-bug-hunt/work/codex-2/sigapp/002-itimer-eintr-in-idle-threads/repro_churn.sh 3.12

It prints the churn.py EINTR counts for none / CTimer / ITimer at 100 Hz plus ITimer at 1000 Hz, then pause_churn.py
for none / CTimer / 3x ITimer. Expected failure: nonzero nanosleep_EINTR only on the ITimer lines, and some ITimer
signal.pause() lines returning in well under 3 s with SIGALRM received: False (3/3 in the last run).
Full output of one repro_churn.sh 3.12 run (04:49Z): observed-repro_churn-3.12.txt (ITimer 5 EINTR at 100 Hz, 8 at
1000 Hz, pause early 0.069 / 1.072 / 0.018 s; none and CTimer 0 EINTR and full 3 s pauses).

Two threads keep starting and joining batches of 4 short-lived threading.Thread workers (20k-iteration loop each);
the main thread sleeps. No code touches the signal mask. glibc blocks all signals inside pthread_create and during
thread exit, so ticks that land there are rerouted the same way:

    SCRIPT=churn.py $D/run.sh 3.12 signal-itimer 100     # main loops libc nanosleep(2 ms) via ctypes for 4 s
    none                 {'nanosleep_ok': 946}
    signal-ctimer 1000Hz {'nanosleep_ok': 874}, {'nanosleep_ok': 644}
    signal-itimer 100Hz  3.12: 5 EINTR / 983, 3.10: 1 / 872, 3.14: 5 / 1002
    signal-itimer 1000Hz 3.12: 16 / 1005 and 27 / 925, 3.10: 14 / 873, 3.14: 3 / 881

    SCRIPT=pause_churn.py $D/run.sh 3.12 signal-itimer   # signal.pause() waiting for signal.alarm(3), 100 Hz
    none 3.001 s True; ctimer 3.001 s True; itimer 0.421 s False, 0.206 s False, 0.652 s False (3/3 early return)
    (pause_churn.py blocks only SIGALRM in the churn threads so the alarm always reaches main; without that, the
    no-profiler run itself can hang because SIGALRM lands on a worker. SIGPROF is never blocked by app code.)

So any ITimer app with thread churn sees occasional EINTR in its idle threads and spurious wake-ups of
signal.pause(), at the default sample rate.

## Observed with an app thread that blocks SIGPROF (ITimer EINTR reproduced 4/4 runs: 3.12 x2, 3.10, 3.14; 20-40% of calls)

    none          {'nanosleep_ok': 119, 'poll_ok': 119}
    signal-ctimer {'nanosleep_ok': 126, 'poll_ok': 126}
    signal-itimer {'nanosleep_EINTR': 60, 'nanosleep_ok': 80, 'poll_EINTR': 53, 'poll_ok': 87}

Additional runs: 3.10 nanosleep_EINTR 29/127 poll_EINTR 27/127; 3.14 30/121, 25/121; 3.12 30/122, 25/122.

About 20-40% of the main thread's nanosleep and poll calls return -1/EINTR under ITimer. Python's own wrappers
(time.sleep, select, socket, Lock.acquire, queue.get, sigtimedwait) retry per PEP 475, but C extensions and
ctypes users that treat EINTR as an error (or as an early wake-up) change behaviour. SA_RESTART
(rust/crates/signal-timer/src/lib.rs:45) does not help: nanosleep/poll/select/epoll_wait and timed waits are never
restarted after a handler runs.

Python-visible variant (pause_early.py): main waits in signal.pause() for a SIGALRM scheduled with signal.alarm(2)
while a worker blocks SIGPROF and spins. signal.pause() does not retry, so it returns on the profiler's SIGPROF:

    SCRIPT=pause_early.py $D/run.sh 3.12 signal-itimer
    none          signal.pause() returned after 2.006 s, SIGALRM received: True
    signal-ctimer signal.pause() returned after 2.016 s, SIGALRM received: True
    signal-itimer signal.pause() returned after 0.119 s, SIGALRM received: False   (2/2 runs; 0.013 s in the other)

Note: without a SIGPROF-blocking thread I saw no EINTR at all, at 1000 Hz with 4 threads, both timers, for nanosleep,
poll, select, recv/accept with timeouts, queue/lock timeouts, sleep, sigtimedwait (see ../p4/eintr.py): on this kernel the
CPU-timer signal is generated on return to user mode of the running thread, so a sleeping thread is only hit when
the kernel reroutes a process-directed ITIMER_PROF signal away from a thread that blocks it.

## Root cause

ITIMER_PROF signals are process-directed. When the thread that consumed the tick blocks SIGPROF, complete_signal()
in the kernel picks another thread that does not block it, typically a sleeping one, and wakes it with
-EINTR. With ITimer, any thread that blocks SIGPROF (C libraries commonly block all signals in their own threads)
causes this. In the churn variant the blocking threads are hypothesised to be glibc's all-signals-blocked
windows in pthread_create (parent around clone, child until start_thread restores the mask) and thread exit (not
verified with tracing, but no app code masks signals and CTimer, which targets one thread, shows 0 EINTR). Likely fix direction: same as 013 (prefer CTimer, or document that ITimer requires that no thread
blocks SIGPROF).
