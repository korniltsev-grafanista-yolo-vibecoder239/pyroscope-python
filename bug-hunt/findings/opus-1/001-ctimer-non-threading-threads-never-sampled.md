<!-- opus-1 finding 001-ctimer-non-threading-threads-never-sampled, promoted from ~/signal-bug-hunt/work/opus-1/weights/001-ctimer-unregistered-threads-invisible (found by subagent opus-1-weights) -->

# CTimer never samples Python threads that were not started by threading.Thread (their CPU disappears from the profile, not even [dropped])

Severity: missing-profile (wrong total weight)
Affected: CPython 3.10, 3.11, 3.12, 3.13, 3.14; SignalTimer.CTimer (the Linux default for ProfilerImplementation.Signal). ITimer and PySpy are not affected.
Commit tested: main 6efc471, wheels ~/signal-bug-hunt/artifacts/wheels-6efc471 (manylinux cp310-cp314)

## Reproduce

    ~/signal-bug-hunt/findings/opus-1/001-ctimer-non-threading-threads-never-sampled/repro.sh 3.12   # or 3.10 / 3.11 / 3.13 / 3.14

It runs foreign.py in docker python:3.X-slim (wheel installed, a capture server from
~/signal-bug-hunt/artifacts/harness-weights on 127.0.0.1:4040, --network none) three times: Signal+CTimer, Signal+ITimer, PySpy.
foreign.py calls configure(sample_rate=100), then starts three Python threads that each burn pure-Python CPU for 2 s wall
(sharing the GIL, ~0.65 s CPU each, measured with time.thread_time() inside the thread):
- w_thread: threading.Thread
- w_raw: _thread.start_new_thread
- w_native: a native pthread created with pthread_create (via ctypes) whose start routine is a ctypes callback, i.e. a thread
  that enters Python through PyGILState_Ensure, the same way C-extension callback threads do.
The main thread only sleeps.

## Observed (3.12, decoded upload, complete root-to-leaf stacks)

Signal + CTimer:

    worker              cpu_s  profile_s   ratio
    w_native            0.703      0.000   0.000
    w_raw               0.600      0.000   0.000
    w_thread            0.728      0.720   0.989
    profile: 0.720 Thread._bootstrap;Thread._bootstrap_inner;Thread.run;body;w_thread;burn      (the only sample in the upload)

Signal + ITimer (same workload; ITimer total is ~65% of CPU on this VMware host for any workload, see STATUS.md; proportions are what matter):

    w_native 0.614 -> 0.420 | w_raw 0.742 -> 0.460 | w_thread 0.704 -> 0.460
    0.460 body;w_raw;burn
    0.460 Thread._bootstrap;Thread._bootstrap_inner;Thread.run;body;w_thread;burn
    0.420 native_entry;body;w_native;burn

PySpy: w_native 0.713 -> 0.620 | w_raw 0.629 -> 0.540 | w_thread 0.686 -> 0.620, stacks as for ITimer.

Expected: with CTimer each thread's stack accounts for ~1/3 of total weight (its measured CPU within sampling noise), like
ITimer and PySpy. Actually, 2/3 of the process CPU is missing and there is no [dropped: ...] pseudo-frame for it, so the
profile looks complete and the user cannot tell that weight was lost.

Reproduced 10/10 (2 runs each on 3.10.22, 3.11.18, 3.12.16, 3.13.18, 3.14.10): w_raw and w_native always 0.000,
w_thread 0.985-0.997 of its CPU.

## Root cause

CTimer arms a timer only for OS thread ids passed to thread_created(): rust/src/signal_backend.rs:193 register_thread is
called only from the Python hook on threading.Thread._set_native_id (python/pyroscope/__init__.py:206-209), from
_register_stack_threads for entries of threading._active (python/pyroscope/__init__.py:243-252) and for the configure()
caller in threads::attach (rust/src/signal_backend.rs:245-279). Threads started by _thread.start_new_thread or by native
code through PyGILState_Ensure never pass through threading.Thread, so they never get a timer_create timer
(rust/crates/signal-timer/src/lib.rs:157-171). Their CPU is never sampled and nothing counts it.
(Side effect: such a thread becomes visible only if it happens to call threading.current_thread(), which creates a
_DummyThread whose __init__ calls the hooked _set_native_id, for example via logging. So whether its CPU shows up depends
on whether it logged something. Verified: with CURRENT_THREAD=1 (the raw and native threads call
threading.current_thread() once before burning) CTimer reports w_native 0.987 and w_raw 0.984 of their CPU on 3.12, and
0.990 / 0.990 on 3.14.)

The Rust doc of signal_sampler::SignalTimer::CTimer says a thread is sampled only after thread_created, but the
user-facing doc (rust/src/lib.rs:345 "Linux only: one timer per python thread on its CPU clock") promises all Python
threads, and CTimer is the default on Linux.

## Coordinator verification (opus-1)

Re-ran repro.sh 3.12 at 2026-12-03T03:51Z: CTimer w_native 0.000, w_raw 0.000, w_thread 0.997 of CPU; ITimer and PySpy show all three threads. Reproduced 1/1 by coordinator (subagent: 10/10 across 3.10-3.14).

Commit tested: main 6efc471 (wheels ~/signal-bug-hunt/artifacts/wheels-6efc471). Reproducer scripts: ~/signal-bug-hunt/findings/opus-1/001-ctimer-non-threading-threads-never-sampled/.

## Real-world instance: gevent's threadpool (opus-1-interplay, verified by opus-1 at ~04:37Z)
gevent starts its hub threadpool workers (gevent.get_hub().threadpool, used by gevent's default DNS resolver and
gevent.threadpool.ThreadPoolExecutor) with the unpatched _thread.start_new_thread, so under CTimer their CPU is never sampled.
gtp1.py: monkey.patch_all(); configure(); hub.threadpool.apply(pool_cpu, (3.0,)) burning 3.0 s CPU.
Coordinator re-run 3.12 CTimer: grand total 0.01 s (one hub-creation sample on the main thread), the 3 s of pool CPU missing.
Subagent: ITimer 1.81 s and PySpy 2.84 s, both on _WorkerGreenlet.run ; _WorkerGreenlet.__run_task ; pool_cpu ; burn.
Reproduce (needs gevent wheels in ~/.cache/opus-1-interplay/pkgs):
    EXTRA_DOCKER_ARGS="-v $HOME/.cache/opus-1-interplay/pkgs:/pkgs:ro" ~/signal-bug-hunt/artifacts/harness/run.sh 3.12 OUTDIR ~/signal-bug-hunt/findings/opus-1/001-ctimer-non-threading-threads-never-sampled/gevent-threadpool-instance/gtp1.py

## Variant: the threading.current_thread() workaround fails after pthread ident reuse (3.10-3.12; opus-1-interplay, verified by opus-1 ~04:45Z)
On 3.10-3.12 a _DummyThread is never removed from threading._active when its OS thread exits. A later foreign thread
that gets the same pthread ident (glibc reuses the descriptor) gets the stale Dummy-1 from current_thread(), so the
hooked _set_native_id is not called again and no CTimer is created for its new tid.
dum2.py: two _thread.start_new_thread threads one after the other, each calls threading.current_thread() then burns
CPU (first_foreign 1.0 s, second_foreign 2.0 s).
Coordinator re-run 3.12 CTimer: both threads report ident 125331195623104, real tids 18 and 19, current_thread()=Dummy-1
with native_id 18 in both; grand total 1.00 s, all on first_foreign; second_foreign (2 s CPU) completely missing.
Subagent: same on 3.10 and 3.11; 3.13/3.14 correct (3.00 s, CPython deletes dummy threads there); PySpy and ITimer show both.
Reproduce: ~/signal-bug-hunt/findings/opus-1/001-ctimer-non-threading-threads-never-sampled/stale-dummythread-ident-reuse/run.sh 3.12
