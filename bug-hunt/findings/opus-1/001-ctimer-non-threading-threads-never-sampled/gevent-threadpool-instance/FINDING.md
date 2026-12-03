# 004 (real-world instance of findings/opus-1/001-ctimer-non-threading-threads-never-sampled): CPU work offloaded to gevent's threadpool is never sampled by Signal CTimer

DUPLICATE-OF / MERGE INTO opus-1 001 (same mechanism: threads not started through threading.Thread never get a CTimer).
Added because gevent's own threadpool (gevent.get_hub().threadpool, also used by gevent's default DNS resolver and
by gevent.threadpool.ThreadPoolExecutor) is a very common real-world trigger. Found by opus-1-interplay.
Severity: missing-profile. Tested: 3.12, 1/1 run per config. Commit main 6efc471, wheels-6efc471, gevent 26.9.0.

## Reproduce
    EXTRA_DOCKER_ARGS="-v $HOME/.cache/opus-1-interplay/pkgs:/pkgs:ro" ~/signal-bug-hunt/artifacts/harness/run.sh 3.12 ~/.cache/opus-1-interplay/repro004 ~/signal-bug-hunt/work/opus-1/interplay/004-gevent-threadpool-cpu-never-sampled-ctimer/gtp1.py
(add PYRO_TIMER=itimer or PYRO_IMPL=pyspy in front for the comparisons)
gtp1.py: monkey.patch_all(); pyroscope.configure(); gevent.get_hub().threadpool.apply(pool_cpu, (3.0,)) where
pool_cpu burns 3.0 s of thread CPU in burn(); the main greenlet just waits.

## Observed (decoded totals)
Signal CTimer: grand total 0.01 s, only a hub-creation sample on the main thread; the 3 s of pool CPU are missing.
Signal ITimer (1.81 s, correct stacks, known ITimer undercount 006):
    1020000000 56.4%  _WorkerGreenlet.run (gevent/threadpool.py:230) ; _WorkerGreenlet.__run_task (gevent/threadpool.py:192) ; pool_cpu (/w/gtp1.py:13) ; burn (/w/gtp1.py:8)
     750000000 41.4%  ... ; pool_cpu (/w/gtp1.py:13) ; burn (/w/gtp1.py:7)
PySpy (2.84 s): same two stacks, 47.2% / 45.4%.

## Root cause
gevent starts pool workers with the unpatched _thread.start_new_thread (gevent._threading), bypassing
threading.Thread._set_native_id, which is the only place python/pyroscope/__init__.py:202-241 registers CTimer threads.
