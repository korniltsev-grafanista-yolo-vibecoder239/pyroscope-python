# STATUS 04:50Z: all angles closed, nothing running.
# Coordinator dedup: 005 -> confirmed 007 (with asan/003); 006 -> confirmed 004 (third reproducer); 008 -> confirmed 008
# (envmatrix; RT-signal EAGAIN impact attached). Still mine, unmerged: 001, 002, 003, 004 (gil_only), 009.

# FINAL SUMMARY (opus-2-load, 2026-12-03 ~04:35Z) - topic exhausted within the shortened window

Candidate findings (005 merged by coordinator into confirmed 007), each with NNN-slug.md + NNN-slug/run.sh (self-contained; uses artifacts wheels for 6efc471,
local python:3.1x-slim images, a host-side ingest server, decodes every upload and compares full stacks vs thread CPU):
- 001 ITimer under-reports CPU silently: 0.06-0.12 at 5-10 kHz (capped at tick rate), ~0.6 at 100 Hz on this VMware host.
  Kernel-level C check included; timer_create(CLOCK_PROCESS_CPUTIME_ID)+si_overrun gives 1.000. wrong-profile.
- 002 CTimer (Linux default) never samples _thread.start_new_thread threads or foreign/native threads calling into
  Python (0.000, 3.10-3.14, PySpy ~1.0); on 3.10-3.12 even foreign threads that call threading.current_thread()
  are invisible after the first one (stale _DummyThread). missing-profile.
- 003 CTimer drops each thread's sub-period remainder: threads with < 1 period of CPU are never sampled
  (ThreadingHTTPServer with 3 ms requests: 0.000 vs PySpy 0.94-1.0; 20 ms threads 0.53; 200 GIL-contending threads 0.83-0.86).
- 004 Signal silently ignores gil_only=True (default): GIL-released thread profiled 0.996 vs PySpy 0.017-0.027. low.
- 005 Drain capped at 64 records/10 ms; under heavy load ring saturates (visible buffer_dropped) and shutdown silently
  discards the queued backlog (~18.5 s CPU, 14-16% of the profile, 3/3 runs when saturated) / time skew into next window.
- 006 Freed exec()-generated code objects resolved as a different (never executed) function: 1-4% of their samples
  (3.10/3.12/3.14, CTimer+ITimer, PySpy 0). Possibly covered by the AGENTS.md "no object identity" note.
Coordinator follow-up (04:35Z): gil_only=True also ignored for zlib.compress threads (Signal 0.996-0.998 vs PySpy
0.04-0.05). time.sleep threads get 0 samples with every implementation. oncpu=False: configure() returns False with no
exception and no upload; the message only shows with enable_logging=True, which is the intended refusal, so not a bug.
_thread.start_new_thread threads are never sampled by CTimer (002, 0.000 on 3.10-3.14).
- 009 (04:41Z) Thread blocking signals via pthread_sigmask: ITimer charges its CPU to another (idle) thread's stack
  (main thread's Thread.join shows 1.4-1.6 s of CPU, masked_leaf absent; 3.10/3.12/3.14); CTimer drops it silently. PySpy correct.
- Coordinator angles 04:45-04:55Z (no new bug):
  * ITimer fairness, 12 GIL-free hash threads each with its own leaf (3.12, 8-10 s, 3 runs): per-thread ratios 0.44-0.83 /
    0.51-0.72 / 0.59-0.75 around the 001 total of 0.62-0.66; per-thread Poisson z-scores within +-2.7 in the 2 runs where I
    computed them, so no thread-delivery bias beyond the 001 undercount. CTimer 0.99-1.00 for every thread. (fair.py, analyze_fair.py)
  * Rates that do not divide 1e9 (7, 333, 3000, 999999): period = floor(1e9/rate) (142857142, 3003003, 333333, 1000),
    error < 1 ns; CTimer weights 0.976-1.000 (the 7 Hz gap is the 003 remainder); ITimer = 001. The push payload has no
    separate sampleRate field; the pprof period/period_type is the only rate info and it is correct.
  * Threads blocked 3 s in time.sleep / Lock.acquire(timeout) / select / socket recv, then burning: CTimer per-thread 0.98-1.00,
    no weight on the blocking frames, no burst on wakeup; ITimer only the 001 loss. (wake.py)
  * Upload window timestamps: 83 consecutive window pairs across all runs, including the saturated ones: within a session
    time_nanos + duration_nanos equals the next window's time_nanos exactly; no overlaps. Gaps appear only between separate
    sessions or processes. The content/time skew under load is the merged confirmed 007.
- greenlet (200 greenlets, 1000 Hz, CTimer+ITimer): no crash, plausible stacks, CTimer total = thread CPU. OK.
Not bugs / not reproduced: see "Angles explored" below. - 008 (added 04:40Z) RLIMIT_SIGPENDING: each CTimer thread permanently uses one per-user slot; with --ulimit sigpending=32,
  20 of 40 busy threads are never sampled (only a WARN with enable_logging); the app's queued RT signals fail with EAGAIN. Low severity.
(005 was merged by the coordinator with asan/003 into confirmed finding 007; no further work on it.) Thread tags (tag_wrapper) are
ignored by Signal (known TODO in signal_backend.rs) - not reported.

# opus-2 load sub-hunt notes

Commit 6efc471. Wheel built by me: artifacts/pyroscope_io-1.4.0-cp31{0..4}-*-manylinux2014_x86_64.whl.
Tools in tools/: ingest.py (saves every push body), decode.py (full root-to-leaf stacks + values), load.py (workload,
env-configured), native_thread.py, analyze.py (profiled CPU per workload leaf vs time.thread_time), run1.sh (one docker run).
Expected CPU always = per-thread time.thread_time() of the workers; profiled = sum of pprof values (cpu ns) of stacks with
that workload's leaf. Host: 16 vCPU VMware guest, kernel 7.0, HZ=1000, shared with other hunters.

## Candidate findings
- 001 ITimer under-reports CPU: capped at the tick rate for sample_rate > HZ (0.12 at 5 kHz, 0.06 at 10 kHz), plus ~0.62
  even at 100 Hz on this host (also in pure C setitimer check -> kernel/VM behaviour; profiler weights 1 signal = 1 period).
- 002 CTimer never samples _thread.start_new_thread threads or native threads calling into Python (ctypes callback): 0.000.
- 003 CTimer loses each thread's sub-period remainder: threads with < 10 ms CPU at 100 Hz never sampled (3 ms/8 ms threads
  -> 0.000, 20 ms -> 0.53); 1000 light long-lived threads 7.3 s CPU -> 0.
- 004 Signal ignores gil_only=True (default): GIL-released hashlib thread profiled 0.996 vs PySpy 0.017.
- 005 Drain capped at 64 records/10 ms: under load (16 GIL-released threads at 2000 Hz) the ring saturates
  (buffer_dropped 6-16%, visible) and at shutdown the queued backlog (~18.5 s CPU) is discarded silently (14-16%);
  with an idle tail the backlog shows up in the next window instead (time skew: 18.7 s CPU in a 3 s idle window).
- 006 Deferred resolution misattributes samples of freed exec()-generated code to whatever code object reuses the
  address (only ob_type is checked): 1-4% of samples in short-lived generated functions land on a never-called
  function (3.10/3.12/3.14, CTimer and ITimer; PySpy 0). Possibly covered by AGENTS.md "no object identity" note.
- 003 also reproduced with http.server.ThreadingHTTPServer: 3 ms requests -> 0.000 CPU profiled (PySpy 0.94-1.0).

## Angles explored, no discrepancy (CTimer unless noted)
- stop/restart 3 sessions, thread started while stopped (3.10, 3.12): all sessions accurate (CTimer 0.99+).
- low rates 1 and 7 Hz: period reported 1e9/rate correctly; CTimer 0.87 at 1 Hz = 003 remainder (2 threads x ~0.7 s).
- 25 x 1 s uploads (crosses the 20-window string-table reset): identical full stacks in every window, totals 0.999/1.000.
- ITimer attribution py vs hash threads proportional (0.68/0.62, i.e. only the 001 loss).
- 3.11/3.13 baselines: 1000 Hz 0.998/1.000, hash threads 0.991/0.998; 002 and 003 reproduce there too.
- 3.14 concurrent.interpreters: subinterpreter CPU attributed to the subinterpreter stack (<module>;sub_main;sub_leaf), 1 resolve_error. OK.
- registration race (threads started right before first configure, 50 threads, 3.10/3.12/3.14, with and without
  setswitchinterval(1e-6)): every thread got samples; not reproduced.
- upload_interval=60 for 65 s (3.13): 2 uploads, 0.999/1.000, nothing lost/duplicated.
- empty-stack samples (no frames) appear with ITimer (3 samples) and PySpy during thread start/exit; minor.
- high sample_rate 1000/5000/10000 one busy thread: ratio 0.998-1.000 on 3.10/3.12/3.14 (overrun counts work).
- 8-16 GIL-released hash threads at 1000-5000 Hz, deep (50) stacks, 6-20 s: ratio 0.991-0.996, only [dropped: contentions]
  0.3-1% (visible). Could not reach the drain ceiling (64 records / 10 ms = 6400 rec/s, ring 65536 slots) on the shared host:
  posix CPU timers fire per tick so records/s <= threads * ~HZ, and the host gave us ~5 cores. Unconfirmed lead only.
- threads started before configure() (PRE=2) on 3.10 and 3.12: sampled (0.993/0.995).
- main thread busy + upload_interval=1 for 10 s: 10 uploads, total 0.998, no loss/dup across windows.
- idle process (2 sleeping threads): no uploads at all (empty windows skipped) - fine.
- short run 0.5 s: final partial window is flushed at shutdown (0.97; missing ~1 sample = the 003 remainder).
- 1000 sleeping threads + 2 busy: busy threads 0.996, sleepers 0 (see 003).
- stack depth > MAX_FRAMES(256): whole sample -> [dropped: truncated] (visible; PySpy also loses these stacks) - not reported.
- ITimer on short-lived threads: ~28% of CPU shows as [dropped: no_thread_state] (thread start/exit time without tstate) - visible, plausible.
- oncpu=False is rejected for Signal with an error (documented in lib.rs) - not a bug.
