# 003: a thread that blocks SIGPROF (pthread_sigmask, common "only the main thread handles signals" idiom) is never sampled by CTimer, and under ITimer its CPU is attributed to another thread's idle stack (main thread's Thread.join)

NOTE (04:28Z): the ITimer half overlaps opus-1 finding 013-itimer-charges-sigprof-blocking-threads-cpu-to-idle-thread
(found by opus-1-weights, native threads). New here: a Python threading.Thread doing the common pthread_sigmask idiom,
and the CTimer half (thread is never sampled at all, empty profile). Merge with 013 if preferred.

Severity: wrong-profile (ITimer: 100% of a busy thread's CPU shown under a sleeping thread's join() stack) and
missing-profile (CTimer: busy thread absent, empty profile). Triage caveat: inherent to SIGPROF-based sampling
(the kernel cannot deliver a blocked signal); but it is silent and undocumented (README/AGENTS.md only discuss
SIGSEGV/SIGBUS masks), and PySpy profiles the same workload correctly. Found by opus-1-interplay.
Affected: Signal CTimer and ITimer; CPython 3.10, 3.12, 3.14 tried (1/1 each, all reproduce).
Commit main 6efc471, wheels ~/signal-bug-hunt/artifacts/wheels-6efc471/.

## Scenario
mask1.py: pyroscope.configure(Signal, 100 Hz); a threading.Thread 'masked-worker' calls
signal.pthread_sigmask(SIG_BLOCK, {SIGPROF}) (MASK=prof; SIGSEGV/SIGBUS stay unblocked so the kindasafe
precondition holds; MASK=all blocks signal.valid_signals(), the usual idiom, same result) and burns 4.0 s of
thread CPU in worker -> worker_cpu -> burn. The main thread only waits in t.join().

## Reproduce
    ~/signal-bug-hunt/work/opus-1/interplay/003-sigprof-masked-thread-cpu-lost-or-misattributed/run.sh 3.12   # or 3.10 .. 3.14

## Observed (3.12, rerun 04:27Z of run.sh with the current mask1.py; full output in repro-output-3.12.txt)
MASK=prof, Signal CTimer: no samples at all (grand total 0).
MASK=prof, Signal ITimer (grand total 2.51 s, all on the WRONG thread and stack):
    2510000000 100.0%  <module> (/w/mask1.py:26) ; main_wait (/w/mask1.py:22) ; Thread.join (threading.py:1149) ; Thread._wait_for_tstate_lock (threading.py:1169)
MASK=none, Signal ITimer (correct attribution, 2.67 s):
    1380000000 51.7%  Thread._bootstrap (threading.py:1032) ; Thread._bootstrap_inner (threading.py:1075) ; Thread.run (threading.py:1012) ; worker (/w/mask1.py:20) ; worker_cpu (/w/mask1.py:13) ; burn (...)
    1280000000 47.9%  ... same thread stack, other burn line
MASK=prof, PySpy (correct, ~3.8 s, all under ... ; worker (/w/mask1.py:20) ; worker_cpu (/w/mask1.py:13) ; burn).
Earlier run with MASK=all (signal.valid_signals()): CTimer 0 samples, ITimer 2.68 s 100% under main_wait ; Thread.join; PySpy 4.16 s correct.
3.10 and 3.14 MASK=prof: CTimer 0 samples; ITimer 2.35 s / 2.42 s all under <module> (26) ; main_wait (22) ; join.
(ITimer totals < 4 s are the separate known undercount, finding 006.) Reproduced 7/7 runs (3.10, 3.12 x3, 3.14).

## Expected
The worker's ~4 s under its own stack (as PySpy), or at minimum: no CPU attributed to a thread that was asleep in
join(), and a warning / documented limitation that threads blocking SIGPROF are invisible.

## Root cause
CTimer (rust/crates/signal-timer/src/ctimer.rs, SIGEV_THREAD_ID): the per-thread timer's SIGPROF stays pending on the
masked thread forever. ITimer (rust/crates/signal-timer/src/itimer.rs): ITIMER_PROF signals are process-directed;
the kernel delivers them to a thread that has SIGPROF unblocked, here the idle main thread, and
rust/src/signal_sampler.rs:24-29 records the receiving thread's current Python stack with full period weight.
