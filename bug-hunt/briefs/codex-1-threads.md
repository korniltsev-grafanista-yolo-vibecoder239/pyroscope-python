# codex-1-threads: thread lifecycle, finalization and ring buffer at signal time (crash / hang hunt)

Read /home/user/signal-bug-hunt/briefs/codex-1-common.md first. Work dir: /home/user/signal-bug-hunt/work/codex-1/threads/

Goal: crash, hang, deadlock or ASAN-report the signal profiler through thread and interpreter lifecycle races, both timers, 3.10-3.14
(ASAN images 3.10/3.12/3.14 and release wheels).
Angles:
- thousands of short-lived threads (threading.Thread, also concurrent.futures pools resizing) while sampling at 1000-10000 Hz; thread exit racing with a pending SIGPROF
  (CTimer timer_delete vs already-queued signal, thread state freed while the handler reads it, tid reuse). Read rust/crates/signal-timer and the thread hooks in rust/src/signal_backend.rs.
- interpreter shutdown / finalization while timers still fire: no explicit pyroscope.shutdown(), daemon threads still burning CPU at exit, sys.exit from main while threads run,
  atexit handlers, os._exit, exceptions at exit, shutdown() called from a thread, shutdown() then configure() again in a loop with threads running (crash or hang only; missing samples are covered elsewhere).
- os.fork() (with and without exec) while profiling at high rate: child crash or hang, multiprocessing with fork start method.
- ring buffer: many threads (100-500) all burning CPU at high rates so the ring fills; resolver thread starved (e.g. lots of GIL contention); check for panics, corrupted records, hangs in shutdown.
- deadlocks: SIGPROF landing while the target thread holds locks the handler or resolver need (malloc, Rust allocator, logging, GIL): look at what the handler path touches.
Not in scope (already found): missing samples for _thread/C threads, sub-period loss, limbo threads at configure, shutdown backlog loss, reinit after Py_Finalize.
