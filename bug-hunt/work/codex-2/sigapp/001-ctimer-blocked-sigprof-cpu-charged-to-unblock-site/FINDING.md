# 001 CTimer: CPU used while a thread blocks SIGPROF is charged, as one huge sample, to the unblock call site

Severity: wrong-profile (low-medium). Python 3.10, 3.12, 3.14 tested (CTimer). ITimer variant is the known finding
opus-1/013 (charged to another thread / no_thread_state); this is the CTimer manifestation, which 013 does not cover.
Commit tested: main 6efc471, manylinux wheels ~/signal-bug-hunt/artifacts/wheels-6efc471.

## Reproduction

    PYRO_TIMER=ctimer ~/signal-bug-hunt/artifacts/harness/run.sh 3.12 ~/.cache/codex-2-sigapp/p1-ctimer \
        ~/signal-bug-hunt/work/codex-2/sigapp/001-ctimer-blocked-sigprof-cpu-charged-to-unblock-site/block_sigprof.py
    sed -n '/== totals/,$p' ~/.cache/codex-2-sigapp/p1-ctimer/decoded.txt
    (PySpy baseline: same with PYRO_IMPL=pyspy; versions 3.10 / 3.14 by changing the first argument.)

The main thread blocks SIGPROF with signal.pthread_sigmask, burns 1.0 s thread CPU in blocked_burn(), unblocks, and
burns 1.0 s in unblocked_burn(). Rate 100 Hz.

## Observed (3.12 CTimer; identical on 3.10 and 3.14, 6/6 runs)

    1000000000  50.0%  <module> (block_sigprof.py:24) ; pthread_sigmask (signal.py:71)
     990000000  49.5%  <module> (block_sigprof.py:25) ; unblocked_burn (block_sigprof.py:15) ; spin (block_sigprof.py:7)
      10000000   0.5%  <module> (block_sigprof.py:25) ; unblocked_burn (block_sigprof.py:15) ; spin (block_sigprof.py:8)

## Expected (PySpy, same script)

    1020000000  51.5%  <module> (:25) ; unblocked_burn (:15) ; spin (:7)
     900000000  45.5%  <module> (:23) ; blocked_burn (:12) ; spin (:7)
      30000000   1.5%  <module> (:23) ; blocked_burn (:12) ; spin (:8)
      30000000   1.5%  <module> (:25) ; unblocked_burn (:15) ; spin (:8)

The stack <module>:23 ; blocked_burn ; spin is missing entirely and its full 1.0 s (exactly 100 periods) is put on the
pthread_sigmask unblock call, which used ~0 CPU. The total is right, the attribution is wrong. Any code that
temporarily blocks SIGPROF (or all maskable signals) around a hot section gets its CPU moved to the unblock site.
A thread that keeps SIGPROF blocked for its lifetime loses all its CPU silently (the pending signal dies with it).

## Variant: thread keeps SIGPROF blocked until it exits (blocked_thread_exits.py), 3.12, 1/1 each

    PYRO_TIMER=ctimer ~/signal-bug-hunt/artifacts/harness/run.sh 3.12 OUT .../blocked_thread_exits.py
    CTimer: 990000000 100.0%  <module>:14 ; main_burn:10 ; spin:5          grand total 0.99 s (worker's 1.0 s absent,
            no [dropped: ...] bucket either)
    PySpy:  1340000000 59.3%  Thread._bootstrap ; _bootstrap_inner ; run ; worker_burn:8 ; spin:5
             920000000 40.7%  <module>:14 ; main_burn:10 ; spin:5

The blocked thread's CPU disappears without trace: the pending SIGPROF and its overruns die with the thread.

## Root cause (hypothesis, consistent with the exact 100-period weight)

The per-thread POSIX CPU timer (rust/crates/signal-timer, CTimer, SIGEV_THREAD_ID) keeps expiring while the signal
is blocked; the kernel keeps one queued SIGPROF and counts later expirations in si_overrun. When the mask is
lifted, the single delivery has si_overrun = 99, and sample_count() (rust/src/signal_sampler.rs:31-36) weights the
current stack by 1 + si_overrun, introduced by 3370108 "preserve CTimer overruns". Overruns from a blocked signal
are not distinguishable from overruns from a delayed handler, so a large overrun probably should be reported as a
separate dropped/unknown bucket rather than charged to the current stack.
