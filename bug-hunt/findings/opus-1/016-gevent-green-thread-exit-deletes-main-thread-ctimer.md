<!-- opus-1 finding 016-gevent-green-thread-exit-deletes-main-thread-ctimer, promoted from ~/signal-bug-hunt/work/opus-1/interplay/002-gevent-green-thread-exit-stops-ctimer (found by subagent opus-1-interplay) -->

# 002: under gevent monkey-patching, the first green threading.Thread that exits deletes the main OS thread's CTimer: all later CPU of the process is missing from Signal CTimer profiles

Severity: missing-profile (high for gevent users: gunicorn/uwsgi gevent workers, Locust, gevent-based servers).
Affected: Signal CTimer; CPython 3.10, 3.11, 3.12, 3.13, 3.14 (all tried, 1/1 run each, 3.12 2/2).
Not affected: Signal ITimer, PySpy, and the same script without monkey.patch_all(). gevent 26.9.0 / greenlet 3.5.6.
Commit main 6efc471, wheels ~/signal-bug-hunt/artifacts/wheels-6efc471/. Found by opus-1-interplay.

## Scenario
gev2.py: `from gevent import monkey; monkey.patch_all()` (the documented first line of every gevent app), then
pyroscope.configure(Signal, CTimer, 100 Hz), then on the main thread: phase1() burns 2.0 s CPU, a
threading.Thread(target=short_task) is started and joined (under gevent it is a greenlet on the main OS
thread; its ident is a greenlet id, its native_id is the main thread's tid 13), then phase2() burns 3.0 s CPU.

## Reproduce
    ~/signal-bug-hunt/findings/opus-1/016-gevent-green-thread-exit-deletes-main-thread-ctimer/run.sh 3.12   # any of 3.10..3.14
Needs gevent, greenlet, zope.event, zope.interface manylinux wheels in ~/.cache/opus-1-interplay/pkgs (present on this
host; the command to download them is in run.sh). boot.py pip-installs them inside the --network none container.
Prints decoded totals for: patched CTimer, unpatched CTimer, patched ITimer, patched PySpy.

## Observed (3.12, decoded totals, complete stacks)
patched, Signal CTimer (grand total 2.00 s; phase2 completely absent):
    1080000000 54.0%  <module> (/w/gev2.py:22) ; phase1 (/w/gev2.py:17) ; cpu (/w/gev2.py:16) ; burn (/w/gev2.py:11)
     870000000 43.5%  <module> (/w/gev2.py:22) ; phase1 (/w/gev2.py:17) ; cpu (/w/gev2.py:16) ; burn (/w/gev2.py:10)
      40000000  2.0%  <module> (/w/gev2.py:22) ; phase1 (/w/gev2.py:17) ; cpu (/w/gev2.py:15)
      10000000  0.5%  <module> (/w/gev2.py:23) ; Thread.start (threading.py:994) ; start_new_thread (gevent/thread.py:108) ; _start_new_greenlet ...
patched, PySpy (grand total 4.93 s) and unpatched Signal CTimer (4.98 s) both show phase2 ~3 s:
    1490000000 30.2%  <module> (/w/gev2.py:25) ; phase2 (/w/gev2.py:18) ; cpu (/w/gev2.py:16) ; burn (/w/gev2.py:10)
    1450000000 29.4%  <module> (/w/gev2.py:25) ; phase2 (/w/gev2.py:18) ; cpu (/w/gev2.py:16) ; burn (/w/gev2.py:11)
     940000000 19.1%  <module> (/w/gev2.py:22) ; phase1 (/w/gev2.py:17) ; cpu (/w/gev2.py:16) ; burn (/w/gev2.py:11)
     760000000 15.4%  <module> (/w/gev2.py:22) ; phase1 (/w/gev2.py:17) ; cpu (/w/gev2.py:16) ; burn (/w/gev2.py:10)
patched, Signal ITimer: phase2 present (3.06 s total; ITimer undercount is the known finding 006).
Same result (phase2 = 0, total ~2.0 s) on 3.10, 3.11, 3.13, 3.14. Uploads after the green thread exit are empty.

## Expected
~2 s phase1 + ~3 s phase2 as in PySpy / unpatched. Green threads share the OS thread; their exit must not stop
sampling of that OS thread.

## Root cause (hypothesis, from code reading; matches observations)
python/pyroscope/__init__.py:202-241 (_install_stack_threads) hooks Thread._set_native_id -> register(ident, native_id)
and Thread._delete (3.11+) / _bootstrap_inner (3.10) -> unregister(ident). Under gevent, ident is a per-greenlet id
but native_id is the shared OS tid. rust/src/signal_backend.rs:193-213: register_thread inserts LIVE[greenlet_id] =
main_tid (thread_created on an already-armed tid), and unregister_thread removes LIVE[greenlet_id] and calls
signal_sampler::thread_removed(main_tid), which deletes the per-thread CPU timer of the main OS thread although
LIVE[main ident] still maps to it. Same mechanism applies to every green "thread" (ThreadPoolExecutor workers,
threading.Timer, libraries starting helper threads) and, presumably, to eventlet's patched threading (not tested).
A refcount per tid, or ignoring Thread objects whose native_id equals another live entry's tid, would avoid it.

## Also eventlet (confirmed 04:21Z)
evl2.py = gev2.py with `import eventlet; eventlet.monkey_patch()` (eventlet 0.41.3, dnspython 2.9.2 wheels in the same pkgs dir):
    EXTRA_DOCKER_ARGS="-v $HOME/.cache/opus-1-interplay/pkgs:/pkgs:ro" ~/signal-bug-hunt/artifacts/harness/run.sh 3.12 ~/.cache/opus-1-interplay/repro002/evl ~/signal-bug-hunt/findings/opus-1/016-gevent-green-thread-exit-deletes-main-thread-ctimer/evl2.py
3.12 Signal CTimer: grand total 1.99 s, only phase1 stacks; PySpy: 5.0 s with phase2 ~2.85 s (1/1 runs each).

## Sampling resumes only when another green thread starts (confirmed 04:32Z, 3.12, 1/1)
gev3.py = gev2.py plus, after phase2, starting a long-lived green thread (threading.Thread(target=gevent.sleep, args=(30,)))
and then phase3() burning 2.0 s. Signal CTimer: phase1 ~2.0 s, phase2 0 s, phase3 ~1.98 s (grand total 3.98 s of 7 s).
signal-timer Timer::thread_created only inserts a timer for a Vacant tid (rust/crates/signal-timer/src/lib.rs:157-171),
so the next green-thread start re-arms the main thread's timer and the next green-thread exit deletes it again:
in a gevent server the main OS thread is only sampled between a green-thread start and the next green-thread exit.
    EXTRA_DOCKER_ARGS="-v $HOME/.cache/opus-1-interplay/pkgs:/pkgs:ro" ~/signal-bug-hunt/artifacts/harness/run.sh 3.12 ~/.cache/opus-1-interplay/repro002/gev3 ~/signal-bug-hunt/findings/opus-1/016-gevent-green-thread-exit-deletes-main-thread-ctimer/gev3.py
No warning or error is logged by pyroscope in this scenario (full workload log: only the script's own prints).

## Realistic trigger: concurrent.futures.ThreadPoolExecutor under gevent (confirmed 04:47Z)
gev4.py: monkey.patch_all(); before_pool() burns 2.0 s; `with ThreadPoolExecutor(4) as ex: ex.map(io_task, range(20))`,
whose workers are green threads that exit at shutdown; then after_pool() burns 3.0 s.
Signal CTimer 3.12 and 3.14 (1/1 each): before_pool 1.99 s, after_pool 0 s (grand total 2.00 s).
PySpy 3.12: before_pool 2.31 s, after_pool 3.00 s.
    EXTRA_DOCKER_ARGS="-v $HOME/.cache/opus-1-interplay/pkgs:/pkgs:ro" ~/signal-bug-hunt/artifacts/harness/run.sh 3.12 ~/.cache/opus-1-interplay/repro002/gev4 ~/signal-bug-hunt/findings/opus-1/016-gevent-green-thread-exit-deletes-main-thread-ctimer/gev4.py

## Coordinator verification (opus-1)

Re-ran run.sh 3.14 at ~04:24Z: gevent-patched CTimer grand total 2.00 s with phase2 (3 s CPU) completely absent; unpatched CTimer, patched ITimer and patched PySpy all show phase1 ~2 s + phase2 ~3 s. Reproduced 1/1 by coordinator (subagent 6/6 on 3.10-3.14). The reproducer needs the gevent/greenlet/zope wheels in ~/.cache/opus-1-interplay/pkgs (download command in run.sh). Probably the highest-impact finding of opus-1: gevent workers (gunicorn -k gevent etc.) lose all CPU samples after the first green thread exits. (Write-up re-synced at ~04:50Z to include the subagent's later addenda, which were not re-run by the coordinator.)

Commit tested: main 6efc471 (wheels ~/signal-bug-hunt/artifacts/wheels-6efc471). Reproducer scripts: ~/signal-bug-hunt/findings/opus-1/016-gevent-green-thread-exit-deletes-main-thread-ctimer/.
