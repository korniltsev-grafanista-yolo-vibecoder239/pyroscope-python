# 005: on CPython 3.10-3.12, a foreign (non-threading) thread that reuses the pthread ident of an earlier foreign thread is never sampled by CTimer, even though it calls threading.current_thread()

Related to findings/opus-1/001 (non-threading threads are never sampled), but a distinct case: there the
_DummyThread created by threading.current_thread() (logging does this) is what makes foreign threads visible
to CTimer, because _DummyThread.__init__ calls the hooked Thread._set_native_id. That workaround only works for
the first foreign thread per pthread ident. Found by opus-1-interplay while following the coordinator's
"two Thread objects share one ident/native_id" suggestion.
Severity: missing-profile. Affected: Signal CTimer on CPython 3.10, 3.11, 3.12 (1/1 run each). Not affected:
3.13, 3.14 (CPython deletes a dummy thread when its OS thread exits), PySpy, ITimer. Commit main 6efc471, wheels-6efc471.

## Scenario
dum2.py: after pyroscope.configure(), two _thread.start_new_thread threads run one after the other. Each calls
threading.current_thread() and then burns CPU: first_foreign 1.0 s, second_foreign 2.0 s. glibc reuses the exited
thread's descriptor, so both threads get the same _thread.get_ident() but different kernel tids.

## Reproduce
    ~/signal-bug-hunt/work/opus-1/interplay/005-stale-dummythread-ident-reuse-foreign-thread-unsampled/run.sh 3.10 3.11 3.12 3.13

## Observed (decoded totals, complete stacks)
3.12 CTimer: threading.current_thread() in the second thread returns the stale Dummy-1 with native_id=17
(real tid 18). Grand total 0.99 s, and second_foreign is missing:
     510000000 51.5%  run (/w/dum2.py:18) ; first_foreign (/w/dum2.py:13) ; cpu (/w/dum2.py:12) ; burn (/w/dum2.py:6)
     460000000 46.5%  run (/w/dum2.py:18) ; first_foreign (/w/dum2.py:13) ; cpu (/w/dum2.py:12) ; burn (/w/dum2.py:7)
3.10: 0.99 s, and 3.11: 1.00 s. Both have only first_foreign stacks and the same stale Dummy-1.
3.13 and 3.14 CTimer: 3.00 s. The second thread gets Dummy-2 with its own tid, and second_foreign has ~2 s:
    1150000000 38.3%  run (/w/dum2.py:18) ; second_foreign (/w/dum2.py:14) ; cpu (/w/dum2.py:12) ; burn (/w/dum2.py:7)
     850000000 28.3%  run (/w/dum2.py:18) ; second_foreign (/w/dum2.py:14) ; cpu ... ; burn (/w/dum2.py:6)
     610000000 20.3%  ... first_foreign ...
PySpy 3.12: 3.69 s with both threads. ITimer 3.12: 2.00 s with both threads (known ITimer undercount).

## Root cause (hypothesis)
CPython 3.10-3.12 never removes a _DummyThread from threading._active when its OS thread exits. A later foreign
thread with the same ident therefore gets the old object from current_thread(), so no new _DummyThread is built
and the hooked _set_native_id is not called (python/pyroscope/__init__.py:206-209). LIVE still maps
ident -> dead tid 17 (rust/src/signal_backend.rs:193), and no timer is ever created for tid 18. No live
thread's timer is removed in this case: the register/unregister mismatch only causes the new thread to be missed.
