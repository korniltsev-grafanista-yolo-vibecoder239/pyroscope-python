<!-- opus-1 finding 008-ctimer-threads-starting-during-configure-never-armed, promoted from ~/signal-bug-hunt/work/opus-1/weights/005-ctimer-threads-starting-during-configure-never-armed (found by subagent opus-1-weights) -->

# CTimer: threads that are starting while configure() runs are never armed, so their CPU is never sampled (race)

Severity: missing-profile (whole threads invisible for the life of the session, no [dropped] frame)
Affected: CPython 3.10, 3.11, 3.12, 3.13, 3.14; SignalTimer.CTimer (default on Linux).
Commit tested: main 6efc471, wheels ~/signal-bug-hunt/artifacts/wheels-6efc471

## Reproduce

    ~/signal-bug-hunt/findings/opus-1/008-ctimer-threads-starting-during-configure-never-armed/repro.sh 3.12 3

race_register.py (docker python:3.X-slim, capture server from ~/signal-bug-hunt/artifacts/harness-weights):
- 4 daemon threads loop on threading.enumerate() (takes threading._active_limbo_lock, as any code that lists threads
  does); 10 spawner threads start 200 threading.Thread workers in total; 5 ms later main calls
  configure(cpu_implementation=Signal, signal_timer=CTimer, sample_rate=100).
- After configure returns, it reads /proc/self/timers and lists live workers whose native_id has no "tid.N" timer ("unarmed").
- Then only the unarmed workers and the same number of armed workers burn pure-Python CPU for 1 s, each in its own
  uniquely named function (w<spawner>_<i>), and thread CPU is measured with time.thread_time().
- PROBE=1 wraps pyroscope._register_stack_threads to record which threads were in threading._limbo with native_id already set
  at the moment it ran.

## Observed

3.12 (one run, decoded upload; stacks are Thread._bootstrap;Thread._bootstrap_inner;Thread.run;worker;w<k>_<i>;burn_race):

    live workers=200 armed timers=189 unarmed workers=12
    armed   workers=12 cpu=0.916s profile=0.940s
    unarmed workers=12 cpu=1.025s profile=0.000s
      w0_0 cpu=0.087 profile=0.000 / w0_1 cpu=0.138 profile=0.000 / w2_0 cpu=0.113 profile=0.000 ...

PROBE=1, 3.10 / 3.12 / 3.13: "in _limbo with native_id at registration: [...] match unarmed: True", i.e. the unarmed
threads are exactly the threads that were in _limbo when _register_stack_threads ran.

Expected: every live Python thread is armed. The unarmed workers' stacks carry ~50% of the profile weight (their share
of CPU, ~1.0 s), like the armed control workers (0.92 s CPU -> 0.94 s). Actually they have 0 weight for the whole session.

Reproduced: 13/15 runs (3 each on 3.10.22, 3.11.18, 3.12.16, 3.13.18; 1/3 on 3.14.10 in this batch; 3.14 hit
in 3 of 6 earlier contended runs too, so 3.14 hits less often), 4-14 unarmed threads out of 200 per run. Without the enumerate() contenders, 0/15 runs hit it,
so the window needs _active_limbo_lock contention, which any thread calling threading.enumerate() or a busy thread
pool start-up provides.

## Root cause

python/pyroscope/__init__.py:202-240 (_install_stack_threads) replaces Thread._set_native_id and then
_register_stack_threads (python/pyroscope/__init__.py:243-252) registers only threads in threading._active.
A thread in Thread._bootstrap_inner that has already called the original _set_native_id but has not yet done
"with _active_limbo_lock: _active[self._ident] = self" (it blocks on that lock and releases the GIL) is in
threading._limbo. It is missed by the _active scan and has already passed the hook, so register_thread
(rust/src/signal_backend.rs:193) is never called for it and no timer_create timer is made for its tid
(rust/crates/signal-timer/src/lib.rs:157-171). A fix would also scan threading._limbo for threads whose _native_id is
set, or register from a hook that runs after the _active insertion (not tested).

## Coordinator verification (opus-1)

Re-ran repro.sh 3.12 2 at ~04:00Z: run 1 had 8 of 200 workers unarmed (exactly the threads in _limbo at registration), run 2 had 10 unarmed (the limbo set also contained one spawner thread, which is why 'match unarmed' printed False). Unarmed workers burned 0.61 s / 0.51 s CPU with 0.000 s profile weight; armed controls 0.40 -> 0.41 s and 0.51 -> 0.54 s. Reproduced 2/2 by coordinator (subagent 13/15).

Commit tested: main 6efc471 (wheels ~/signal-bug-hunt/artifacts/wheels-6efc471). Reproducer scripts: ~/signal-bug-hunt/findings/opus-1/008-ctimer-threads-starting-during-configure-never-armed/.
