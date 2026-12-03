# opus-1 subagent: registry (TOPIC=registry)

Read /home/user/signal-bug-hunt/briefs/opus-1-common.md first and follow it. Hard deadline 2026-12-03T05:30Z; stop new
angles at 05:10Z, then only confirm reproducers and write FINDING.md. Everything written by 05:20Z. You have about
30 minutes: be very fast, reuse existing scripts, build nothing.

Reuse: wheels ~/signal-bug-hunt/artifacts/wheels-6efc471/; harness ~/signal-bug-hunt/artifacts/harness-weights/ with example
workloads + run.sh + analyze.py in ~/signal-bug-hunt/work/opus-1/weights/001-ctimer-unregistered-threads-invisible/ (per-thread CPU
vs profile weight, complete stacks) - copy that directory and adapt foreign.py; it is the fastest start.

Already confirmed (do NOT re-report): ~/signal-bug-hunt/status/opus-1.md "Confirmed findings", especially 001 (non-threading
threads never armed, incl. gevent threadpool and stale _DummyThread ident reuse), 008 (threads in _limbo during configure),
016 (gevent green thread exit deletes main thread timer), 017 (stale tid/ident entries after tid wrap).

## Hunting focus: other ways the CTimer thread registry (python/pyroscope/__init__.py _install_stack_threads /
_register_stack_threads, rust/src/signal_backend.rs register_thread / unregister_thread / threads::attach,
rust/crates/signal-timer/src/lib.rs thread_created / thread_removed) gets out of sync with real threads, on 3.10, 3.12, 3.14:
- a threading.Thread whose run() raises, threads killed by SystemExit, threads still running after pyroscope.shutdown() and into
  a new configure(), daemon threads during interpreter shutdown (does the final upload contain their CPU?)
- threading.Thread subclasses that override start()/run()/_bootstrap, threading.Timer, concurrent.futures.ThreadPoolExecutor
  workers created before configure() and reused after, asyncio.to_thread / loop.run_in_executor
- a thread that calls threading.current_thread() before it is in _active (inside _bootstrap_inner, e.g. via a settrace /
  setprofile hook set by threading.settrace or threading.setprofile) - does it get registered twice or under a _DummyThread?
- many threads registering/unregistering concurrently with configure()/shutdown() in a loop (lost or double registrations)
Measure per-thread CPU (time.thread_time) vs profile weight; a thread with real CPU and 0 weight (or weight on the wrong thread)
is the signal. Write each reproduced finding as ~/signal-bug-hunt/work/opus-1/registry/NNN-slug/FINDING.md per the common rules.
