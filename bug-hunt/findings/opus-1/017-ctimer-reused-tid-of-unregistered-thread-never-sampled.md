<!-- opus-1 finding 017-ctimer-reused-tid-of-unregistered-thread-never-sampled, promoted from ~/signal-bug-hunt/work/opus-1/reconfig/001-ctimer-stale-tid-never-sampled (found by subagent opus-1-reconfig) -->

# CTimer thread registry keeps entries of exited threads: a thread that later gets their tid is never sampled, a reused ident deletes a live thread's timer, and a new session arms the stale tid on unrelated threads

Severity: medium-low (silent loss of a thread's CPU for the rest of the session, no [dropped] marker; needs tid reuse,
i.e. a pid wrap, plus a stale registry entry). Signal implementation, SignalTimer.CTimer only.
Commit: main 6efc471, wheels ~/signal-bug-hunt/artifacts/wheels-6efc471/.

Affected:
- Python 3.10: any threading.Thread that was already running when the CTimer thread hooks were installed
  (first CTimer configure() in the process; e.g. configure() after starting a thread pool or web server workers,
  or a CTimer session B after an ITimer/PySpy session A) and that exits later.
- Python 3.10-3.14: any _DummyThread, i.e. a thread not started by threading.Thread that called
  threading.current_thread() (directly or via logging etc.; C-extension/native threads calling into Python).
  Its _DummyThread.__init__ calls _set_native_id, which the hook turns into register_thread(), but nothing ever
  calls unregister_thread() for it.
- Not affected (controls): 3.10 threads started after configure() (the _bootstrap_inner hook unregisters them),
  3.11+ threading.Thread started before configure() (_delete hook runs for running threads).

## Reproduce
    ~/signal-bug-hunt/findings/opus-1/017-ctimer-reused-tid-of-unregistered-thread-never-sampled/repro.sh
Runs tidreuse.py in python:3.10/3.11/3.12/3.14-slim (docker, no network, capture server, 100 Hz CTimer). Docker is
started with --cap-add SYS_ADMIN --security-opt systempaths=unconfined --security-opt apparmor=unconfined only so
that pidmax_tidreuse.py can set the container pid namespace's own kernel.pid_max to 2000 (per-pidns since Linux 6.14;
the host value stays 4194304) and the tid wrap happens after ~1700 thread creations instead of ~4M. Single case:
    run_tid.sh 3.10 OUTDIR pre      # or: post (control), dummy

Script steps (tidreuse.py): (1) a "stale" thread runs w_stale and gets tid T (>= 300, since tids < 300 are not reused
after a wrap); MODE=pre starts it before configure(), MODE=dummy uses _thread.start_new_thread + threading.current_thread();
it gets a 256 MiB stack and the freed range is then filled with mmap, so no later thread inherits its pthread_t
(= threading ident; ident reuse makes register_thread clean the stale entry, which hides the bug - the script reports
ident_reused). (2) the stale thread exits. (3) short threading.Threads are created until one gets tid T; that "victim"
burns ~1 s CPU in w_victim. (4) main burns 0.5 s in w_main.

## Observed vs expected (decoded uploads, full root-to-leaf stacks, weight in seconds; machine was loaded, CPU < 1 s)
3.10 MODE=pre (bug), victim burned 0.707 s CPU (time.thread_time) on tid 402:
    0.410 s  <module>:3;run_path:289;_run_module_code:96;_run_code:86;<module>:62;w_main:16;burn:12
    0.090 s  <module>:3;run_path:289;_run_module_code:96;_run_code:86;<module>:60;start:935
    (no w_victim stack at all; expected ~0.70 s on
     _bootstrap:973;_bootstrap_inner:233;_bootstrap_inner:1016;run:953;probe:55;w_victim:15;burn:12)
3.10 MODE=post (control), victim 0.388 s CPU:
    0.380 s  _bootstrap:973;_bootstrap_inner:233;_bootstrap_inner:1016;run:953;probe:55;w_victim:15;burn:12
3.11 MODE=pre (control), victim 0.244 s CPU:
    0.240 s  Thread._bootstrap:1002;Thread._bootstrap_inner:1045;Thread.run:982;probe:55;w_victim:15;burn:12
3.14 MODE=dummy (bug), victim 0.473 s CPU: no w_victim stack, only w_main 0.31 s and the stale native thread
    0.060 s  _start_stale.<locals>.native:35;w_stale:14;burn:12
Same for 3.10/3.12/3.13 MODE=dummy in runs where ident_reused=False (3.10 0.642 s, 3.12 0.467 s, 3.13 0.511 s CPU,
weight 0 each).

Reproduced: 3.10 pre: victim weight 0 in 4/4 runs with ident_reused=False (4 further runs had ident_reused=True and were
sampled correctly, as expected: ident reuse cleans the stale entry); dummy: weight 0 in 5/5 runs with ident_reused=False (3.10, 3.12, 3.13, 3.14x2);
controls 3.10 post (3/3) and 3.11 pre (3/3, 2 of them with ident_reused=False) always sampled within 2%.

## Root cause
- rust/src/signal_backend.rs register_thread/unregister_thread: LIVE maps ident -> tid, and the Timer keeps a
  per-tid CTimer map. When a registered thread exits without unregister_thread() (3.10 threads that were already in
  Thread._bootstrap_inner when python/pyroscope/__init__.py:_install_stack_threads wrapped it; any _DummyThread on all
  versions), its entry (tid T, a POSIX CPU timer bound to the dead task) stays in the map.
- rust/crates/signal-timer/src/lib.rs Timer::thread_created: `if let Entry::Vacant(e) = ...entry(tid)` - when a new
  thread later gets the same tid T, register_thread -> thread_created finds the stale Occupied entry and does nothing,
  so the new thread is never armed (the old timer is tied to the exited task and never fires). The doc comment says
  "call thread_removed before its tid is reused", which the hooks cannot guarantee for these threads.
- Possible fix direction (not applied): replace the entry when a tid is (re)registered with a different ident, or
  re-create the timer unconditionally in register_thread; make _DummyThread / pre-existing 3.10 threads unregister.
Related but distinct: 001 (non-threading threads never armed), 008 (limbo race).

## Variant B: across shutdown()+configure(), the stale tid is re-armed on whatever thread owns it now
    PIDMAX=pidmax_tidreuse2.py ./run_tid_any.sh 3.12 OUTDIR x      # (in this directory)
tidreuse2.py: session A (CTimer) runs a _DummyThread (tid T=406) that exits; shutdown(); tids are churned until the
next tid is T and a native C thread (nativeburn.so, pthread_create, no Python thread state, signals not blocked) starts
with tid T and burns 1 s; configure() session B; main sleeps 1.5 s in w_idle. threads::attach
(rust/src/signal_backend.rs:245-276) arms every tid still in LIVE, including the stale T, so the unrelated native
thread gets a CPU timer. Observed session B upload (sessB):
    0.950 s  [dropped: no_thread_state]:0
Expected: no samples for that thread (CTimer does not arm threads that were never registered, cf. finding 001), i.e. an
empty/near-empty sessB profile. Reproduced 1/1 (native_cpu 1.000 s, native_has_T True, ident_reused False). If the tid
were reused by another kind of thread (e.g. one blocking nothing that later gets a Python thread state through
PyGILState_Ensure) the samples would be attributed to that thread's Python stack instead.

## Note on pid_max
All runs used a per-pid-namespace kernel.pid_max=2000 inside the container, only to make the tid wrap fast. The code
path does not depend on it: with the default 4194304 the same happens after ~4.2M thread/process creations (a run at the
default limit was started but stopped at ~160k tids because thread churn on the loaded host was only ~1.4k/s).
Hosts with kernel.pid_max=32768 (still the kernel default without systemd's override) wrap after 32k creations.

## Variant C: a running, sampled thread silently loses its CPU timer mid-session (3.11-3.14 reproduced)
    PIDMAX=pidmax_tidreuse3.py ./run_tid_any.sh 3.12 OUTDIR x      # (in this directory; analyze_tid's KeyError at the end is harmless)
tidreuse3.py: session A: _DummyThread D (ident X, tid T=406) exits -> stale LIVE entry X -> T. Stopped: tids wrap, Python
thread V gets tid T. Session B configure(): attach arms T, so V is sampled; V burns 1 s in w_v_before. Then a new
threading.Thread N gets D's old pthread_t (ident X, tid 411). register_thread(X, 411) sees previous tid T != 411 and
calls thread_removed(T) (rust/src/signal_backend.rs:193-205), deleting V's live timer. V burns 1 s in w_v_after.
Observed sessB (3.12, v_before_cpu 0.975 s, v_after_cpu 0.993 s):
    0.970 s  Thread._bootstrap:1032;Thread._bootstrap_inner:1075;Thread.run:1012;victim:44;w_v_before:16;burn:13
    (no w_v_after stack; expected ~0.99 s on ...;victim:46;w_v_after:17;burn:13)
Reproduced 6/6 runs where new_ident_is_X=True: 3.11, 3.12 x2, 3.13, 3.14 x2 (w_v_after weight 0 every time, CPU 0.93-0.99 s).
Control: the 3.10 run where the ident was not reused (new_ident_is_X=False) kept sampling V:
    0.970 s  _bootstrap:973;_bootstrap_inner:233;_bootstrap_inner:1016;run:953;victim:46;w_v_after:17;burn:13
Same root cause: LIVE keeps ident -> tid of a thread that exited without unregister_thread(), so a later
register_thread() for that ident removes the timer of whatever thread owns the tid now.

## Coordinator verification (opus-1)

Coordinator re-runs (~04:35Z and ~04:46Z): variant A: 3.10 MODE=pre victim (tid 402, 0.998 s CPU) weight 0, 3.14 MODE=dummy victim (tid 406, 0.995 s CPU) weight 0; control 3.10 MODE=post 0.992 s CPU -> 0.990 s weight (all ident_reused=False). Variant C (3.12, run_tid_any.sh with pidmax_tidreuse3.py): new_ident_is_X=True; victim V sampled before (0.848 s CPU -> 0.840 s on ...;victim:44;w_v_before) and then completely unsampled after the new thread reused the stale ident (w_v_after 0.980 s CPU -> no stack at all), i.e. a live thread's CPU timer is deleted mid-session. Variant B not re-run by coordinator (subagent 1/1). Reproduced: A 2/2 + control 1/1, C 1/1 by coordinator. Needs a tid wrap; the reproducer lowers kernel.pid_max inside its own pid namespace (docker --cap-add SYS_ADMIN, systempaths/apparmor unconfined) only to make the wrap fast.

Commit tested: main 6efc471 (wheels ~/signal-bug-hunt/artifacts/wheels-6efc471). Reproducer scripts: ~/signal-bug-hunt/findings/opus-1/017-ctimer-reused-tid-of-unregistered-thread-never-sampled/.
