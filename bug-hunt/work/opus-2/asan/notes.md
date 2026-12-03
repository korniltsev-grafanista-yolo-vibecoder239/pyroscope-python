# FINAL SUMMARY (opus-2-asan, final 04:55Z; topic exhausted within the shortened deadline)

Candidates (each NNN-slug.md + NNN-slug/run.sh, commit 6efc471):
- 001 ASAN heap-use-after-free in python-resolve Resolver::resolve_stack: deferred resolution reads code objects freed after the
  sample (exec/compile, eval'd lambdas, stdlib namedtuple/make_dataclass churn, subinterpreter close). Release builds then
  misattribute samples (e.g. worker_0;dyn_3_*; 0.26% on 3.14, 0.69% on 3.12, 1.30% on 3.10; up to 3% inverted
  lambda/genexpr stacks in a natural eval workload). Reproduced on ASAN 3.14/3.13/3.12/3.10, CTimer+ITimer.
  NOTE: crate docs call address-reuse misattribution a known limitation; coordinator should decide whether to file.
- 002 qualname/filename > 4096 chars -> the whole stack (all frames) is dropped as [dropped: resolve_error] (low).
- 003 shutdown() never drains the ring buffer: samples since the last 10 ms drain (+ backlog under GIL-free load, 14% of CPU in
  a 12-thread hashlib run) are lost and not counted. Tail: CTimer 0.47-0.69 vs 0.93 with a 50 ms idle gap.
- 004 CTimer (Linux default) never samples threads not started via threading.Thread (_thread.start_new_thread; likely native
  threads): 0.00 s of 2.00 s CPU; ITimer and PySpy see them. 3.14, 3.12 and 3.10.
- 004 also: threads started inside a 3.14 subinterpreter are never sampled by CTimer (own threading module, no hooks).
- 005 Python 3.10 + CTimer: threads already running at configure() are never unregistered; when their tid is reused the new
  thread is never sampled (0.00 s vs 1.99 s control; tid reuse forced via ns_last_pid in a --privileged container).

ASAN integration baseline (-profiler=signal): 3.14 run1 + -count=5 (Signal|Callbacks) ALL PASS; 3.13 -count=1 ALL PASS; 3.12 -count=2 ALL PASS (38 PASS,
0 FAIL); 3.10 -count=2: 35 PASS, 1 FAIL = TestPythonSignalProfilerCTimerOverruns iteration 2 (workload did not exit within the test's 1 min while host load avg was ~61; rerun -count=3 passed in 30.7/58.4/25.9 s -> load-sensitive timeout, the 10us-burst/25us-sleep workload's wall time balloons under load; NOT a profiler hang). No other flaky failures. The integration suite never triggers 001 because
its workloads do not free code objects.
ASAN stress (stress/stress.py, both timers, 1000 Hz and 10 kHz, 3.14/3.13/3.12/3.10): no ASAN report, crash or hang in any scenario that
keeps code alive (threads x32, thread churn, daemon churn, restart cycles, restart+churn, racing configure/shutdown from 4 threads,
deep/variable recursion up to 600 frames, generators incl. abandoned ones, asyncio with cancellation, exceptions through deep
frames, gc with __del__, map/sorted callbacks, Python signal handlers at 1 kHz, fork loops, small thread stacks at RecursionError,
35 s runs crossing the 20-window string-table reset, Signal + memory profiler, sys.settrace/sys.monitoring toggling on 3.12/3.14).
Artifacts: artifacts/asan-3.14, asan-3.13, asan-3.12, asan-3.10 wheels + local images pyroscope-python-asan:{3.14,3.13,3.12,3.10}.
Flaky: 3.10 CTimerOverruns timed out once (1/5 runs) at host load ~61; 3/3 reruns passed in 26-58 s vs a 60 s limit -> tight test timeout, not a profiler hang.


## Follow-up for coordinator (04:53-05:20Z): look for ASAN reports NOT in Resolver::resolve_stack on freed code (3.10 / 3.12)
Result: NONE found. Coordinator's 002-not-filed and 001->confirmed 004 noted.
- 3.10 ASAN integration (-profiler=signal, -count=2): 35 PASS, 1 load-induced timeout (CTimerOverruns, reruns 3/3 pass); 3.12 -count=2 all pass;
  3.13 -count=1 all pass. No ASAN report in any integration container.
- 3.10 stress, both timers, halt_on_error=1 (any report would abort): callbacks generators asyncio exceptions threads churn churn_daemon
  restart restart_churn deep deep_var gc pysignals fork tracing concurrent_lifecycle -> 0 reports (logs/batch-3.10*.txt).
  10 kHz CTimer (callbacks generators exceptions asyncio pysignals gc) and 10 kHz ITimer (callbacks generators exceptions asyncio threads):
  0 reports, no invalid_code_type/read_errors drops. 3.12: same scenario set + restart_churn/churn_daemon/tracing -> 0 reports.
- To unmask anything hidden behind the known resolver UAF, codechurn ran with halt_on_error=0:suppress_equal_pcs=0 on 3.10 and 3.12,
  both timers (logs/asan-noh-3.1x-codechurn-*.log, 2178-2599 reports per 6 s run). Every report's #0 is in python-resolve
  (resolve_stack, lines::resolve, lines::v3_10/v3_11::line_number, strings::read, kindasafe::slice called from strings::read).
  0 reports with an unwinder/signal-handler frame; 0 stack-use-after-return; types only heap-use-after-free, heap-buffer-overflow
  and 1 unknown-crash at 0xbebebebebebebec6 (ASAN malloc fill pattern = pointer read from a reallocated chunk at a freed code
  address) -> all follow-on effects of the known freed-code finding. No string over-read on live objects (3.10 strings::read
  reports occur only in code-churn runs).
- ITimer at 10 kHz reports ~6-7% of CPU: setitimer resolution / one-signal-per-tick on this host (raw setitimer already gets only 70% at 1 kHz);
  environmental, not filed.

# opus-2-asan notes (sub-hunter, topic asan)

Commit under test: 6efc471 (main). Worktree: ~/.vibe/worktrees/pyroscope-python/tw/hunt-opus-2-asan
Local-only Dockerfile tweaks (uncommitted): make -j6, CARGO_BUILD_JOBS=4, `ulimit -n 65536` before the kindasafe cargo test (no functional change).

## Timeline
- 03:45Z building pyroscope-python-asan:3.14 (lock artifacts/BUILDING-asan-3.14)

## Tools
- tools/pprofsink.py: tiny push sink (saves gzip PushRequest bodies) + pure python pprof decoder.

## Angles / status (04:05Z)
- Built pyroscope-python-asan:3.14 + ASAN wheel (artifacts/asan-3.14). Gotcha: buildkit RLIMIT_NOFILE is huge, ASAN symbolizer fork
  spins closing fds -> kindasafe ASAN tests "hang"; fixed by `ulimit -n 65536` before cargo test (environmental, not a bug).
- Integration suite -profiler=signal on ASAN 3.14: run1 ALL PASS (Callbacks itimer/ctimer, ITimer, CTimer, CTimerOverruns, RawFork x2,
  ArmingFailure, Lifecycle x6, memory). -count=5 for 'Signal|Callbacks' running.
- stress/stress.py scenarios (ASAN 3.14, both timers, 1000 Hz, --cpus=4): threads, churn, churn_daemon, restart, restart_churn, deep_var,
  generators, asyncio, exceptions, gc, callbacks, pysignals, fork -> NO ASAN report, exit 0.
  codechurn, subinterp, subinterp_threads -> ASAN heap-use-after-free in resolver => 001.
- 001: resolver reads freed code objects (ASAN UAF; release build misattributes, e.g. worker_0;dyn_3_*). Documented limitation? flagged.
- 002: qualname > 4096 chars drops whole stack (low).
- 003: shutdown() never drains the ring: last <=10 ms of samples (+ any drain backlog under GIL-free load) silently lost. (04:15Z)
- 04:10Z integration -count=5 'Signal|Callbacks' on ASAN 3.14: ALL PASS (868 s).
- concurrent_lifecycle (4 threads racing configure/shutdown + burners + churners), ASAN 3.14, both timers: no report, counters consistent.
- small thread stacks (threading.stack_size 53 KiB release / 100 KiB ASAN minimum) + C-recursion to RecursionError at 5000 Hz: no crash.
- 3.12 + 3.10 ASAN image+wheel built; stress batches: only codechurn reports (001) on both. 10 kHz batches clean on all three.
- 004 CTimer misses _thread threads; 005 3.10 stale CTimer entry + tid reuse. (04:25-04:32Z)
- Signal + mem_enabled (MEM=4096 heap sample size) under ASAN: no new report (codechurn_main still 001, also single-threaded).
- Dead ends:
  * extra `__init__` frame (filename `__init__`, line 0) between caller and Class.__init__ on 3.13/3.14: CPython's init shim frame;
    PySpy shows the same, so not signal-specific.
  * ITimer captures only ~60-70% of CPU at 100/1000 Hz: raw python signal.setitimer(ITIMER_PROF) on this host also gets only 70% of
    expected ticks without pyroscope -> kernel/VM behaviour, not pyroscope.
  * CTimer short-lived threads (churn) ratio 0.15-0.26: threads that live < 1 period of CPU never get a CPU-timer tick, and
    thread create/teardown CPU is outside registration; ITimer attributes it to [dropped: no_thread_state]. Inherent to per-thread timers.
  * restart cycles: single-thread configure/burn/shutdown x10 accounts 98% (CTimer) -> no loss at restart.

## Unconfirmed leads
- Samples with an EMPTY stack (zero frames) are uploaded as-is: CPU in threads that have a tstate but no Python frame
  (thread bootstrap/teardown, subinterpreter create/close). Seen in stress logs: restart_churn ITimer 10.3%, subinterp 8.7%,
  threads ITimer 0.9%, churn ITimer, 3.10 restart CTimer. Not filed: arguably legit CPU, unclear how py-spy/server treat it
  (py-spy skips frame-less threads). Could deserve a [no python frames] pseudo-frame or a drop reason.
- qualname/filename > 4096 chars -> Error::Length -> whole stack dropped as resolve_error (python-resolve strings.rs MAX_STRING_CHARS). Design bound? not yet tested.
- stacks > 256 frames -> whole stack dropped as [dropped: truncated] (python-unwind MAX_FRAMES). Documented, likely by design.

## How to rerun the stress harness
    cd /home/user/signal-bug-hunt/work/opus-2/asan
    SIGNAL_TIMER=CTimer|ITimer [SAMPLE_RATE=1000] [IMAGE=pyroscope-python-asan:3.14] [WHEEL_DIR=.../artifacts/asan-3.14] stress/run.sh SCENARIO SECONDS
    scenarios: threads churn churn_daemon restart restart_churn deep deep_var generators asyncio exceptions gc codechurn codechurn_main
               callbacks pysignals fork mixed subinterp subinterp_threads concurrent_lifecycle tracing   (MEM=<bytes> adds mem_enabled)
    batch: TAG=-3.12 IMAGE=... WHEEL_DIR=... SCENS="..." TIMERS="CTimer ITimer" ./batch-asan.sh   (one summary line per run)
    integration: ./run-integration.sh 3.14 -count=1 [-run REGEX]   (ASAN image + artifacts/asan-<ver> wheel, -profiler=signal)
    Output prints the decoded profile (complete root->leaf stacks + weights) and SUMMARY ratio = sampled / process CPU.

## Late dead ends (04:30-04:40Z)
- 001 amplification via drain backlog (8 GIL-free hashlib threads + code churn, --cpus=12): no increase in misattribution
  (0.05% vs 0.19%) under a loaded host; not pursued.
- sys.settrace / sys.monitoring toggling under ASAN 3.12/3.14, both timers: clean.
