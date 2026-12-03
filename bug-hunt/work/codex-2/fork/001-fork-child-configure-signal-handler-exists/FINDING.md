# 001 Fork child of a profiling parent cannot start the Signal profiler ("failed to install the signal handler: entity already exists"); child silently uploads nothing, and the parent's leaked CTimer keeps arming the child's threads

Severity: missing-profile (child profile is 100% missing, silently: configure() returns None and nothing is raised or logged unless enable_logging=True).
Python: 3.10, 3.11, 3.12, 3.13, 3.14 (all reproduced). Timers: CTimer and ITimer.
Commit tested: main 6efc471 (prebuilt wheels ~/signal-bug-hunt/artifacts/wheels-6efc471).

## Scenario

The parent process runs pyroscope with cpu_implementation=Signal and calls os.fork(). The child calls
pyroscope.configure() itself and does work. This is the pre-fork-server pattern: gunicorn --preload, or a
master that profiles itself, with workers that call configure() in a post_fork hook. The fork
warning text says "configure Pyroscope after forking". PySpy supports this. The Rust after_in_child hook
(rust/src/lib.rs:48) is written to make it work: it leaks the old agent, resets the STATE mutex and clears
AGENT_RUNNING so the child can configure again. The project's own manual test
scripts/tests/test_fork_warning.py:38 fork_and_configure_in_child forks while an agent runs. It fails with
"child failed to configure a new Pyroscope agent after fork" unless configure() and shutdown() succeed in
the child. So this is intended to work, and it does for the default backend. The Signal integration tests
(integration-test/testdata/signal_lifecycle_workload.py:31 ctimer_shutdown_fork) cover only
shutdown-before-fork.

## Reproduce

    ~/signal-bug-hunt/work/codex-2/fork/001-fork-child-configure-signal-handler-exists/repro.sh            # all 3.10-3.14, signal ctimer/itimer + pyspy
    ~/signal-bug-hunt/work/codex-2/fork/001-fork-child-configure-signal-handler-exists/repro.sh 3.12 ctimer signal

repro.sh runs child_configure.py through ~/signal-bug-hunt/artifacts/harness/run.sh. That uses docker
python:3.X-slim, the 6efc471 manylinux wheel, the capture server and --network none. Then check.py decodes
the uploads. Workload: the parent burns 1 s in parent_burn, forks, and burns 1 s more. The child calls
configure(app_name='child', enable_logging=True), then burns 1.5 s split between its main thread
(child_main) and one threading.Thread (child_thread), then calls shutdown().

## Observed (Signal, every version and both timers, 5/5 repeats on 3.12 for each timer)

    ERROR pyroscope-python > failed to start agent: Other: Signal: failed to install the signal handler: entity already exists
    child configure returned None
      parent: total 1.87s
          1.86s  99.5%  <module> ; parent_burn ; burn_until
      child: total 0.00s          <- no upload with service_name=child at all
    FAIL

## Expected (PySpy, same script, PASS on every version)

    child: total 1.51s
      <module> ; child_main ; burn_until                                                          ~52%
      Thread._bootstrap ; Thread._bootstrap_inner ; Thread.run ; child_thread ; burn_until       ~48%

The Signal backend gives the same expected profile when shutdown() runs before the fork
(~/signal-bug-hunt/work/codex-2/fork/explored/supported.py, 3.12 CTimer: child 1.48 s, 44%/39% + line splits). Only
fork-while-running is broken.

## Second symptom (same root cause): the child keeps getting SIGPROF from the leaked CTimer

child_leak.py: the parent profiles with CTimer and forks. The child never configures (or calls
pyroscope.shutdown()), then starts a threading.Thread. /proc/self/timers in the child shows a new POSIX
CPU timer that sends signal 27 (SIGPROF) to the new thread:

    child /proc/self/timers while a child thread runs:
    ID: 0
    signal: 27/0000000000000000
    notify: signal/tid.19
    ClockID: -154

So a fork child that does not use pyroscope at all still has every thread it creates sampled by the
leaked parent session, at the parent's rate. The samples go into a ring buffer that nobody drains. The
child pays the signal and unwind overhead. A SIGPROF handler the child installs itself also gets these
signals. child_sigprof.py (3.12, output in child_sigprof-3.12.txt) shows this: the child, which never uses
pyroscope, installs signal.signal(SIGPROF, counter) and runs one thread for 0.5 s of CPU.
"SIGPROF handler ran 49 times" with a profiling parent (~0.5 s x 100 Hz); 0 times when the parent does not
profile (PARENT=0). Hypothesis, not tested: blocking calls see EINTR.
Run: EXTRA_DOCKER_ARGS="-e PARENT=1" ~/signal-bug-hunt/artifacts/harness/run.sh 3.12 OUT child_sigprof.py
Calling pyroscope.shutdown() in the child does not stop the leaked timer either:
Run: EXTRA_DOCKER_ARGS="-e CHILD_SHUTDOWN=1" ~/signal-bug-hunt/artifacts/harness/run.sh 3.12 OUT child_leak.py (also without the env var).

## Root cause (verified against the code and the error message)

- rust/src/lib.rs:48-58 at_fork_after_in_child leaks the running agent with ffikit::at_fork_after_in_child.
  The leaked agent still owns a SignalHandlerSession, and its SignalHandler guard is never dropped. The
  TODO at rust/src/lib.rs:49-51 says the hook does not yet "reset ACTIVE/HANDLED_SIGNALS".
- rust/crates/signal-timer/src/lib.rs:33-40: HANDLED_SIGNALS still contains SIGPROF in the child, so
  SignalHandler::install returns io::ErrorKind::AlreadyExists. SignalHandlerSession::start
  (rust/src/signal_sampler.rs:115) maps this to "failed to install the signal handler". The timer
  ACTIVE flag (signal-timer/src/lib.rs:101) would also refuse Timer::start right after.
- rust/src/signal_backend.rs:184 threads::TIMER still holds the parent's SharedTimer in the child, because
  detach() only runs on a clean session stop. register_thread therefore calls thread_created for every
  new child thread (signal_backend.rs:192-202), which gives the second symptom.
- configure() hides the failure: initialize_agent logs the error, returns None and does not raise.

## Also reproduced through concurrent.futures.ProcessPoolExecutor (mp_pool.py)

The parent profiles with Signal. Workers call pyroscope.configure() in the pool initializer. With the
platform default start method (fork on Linux 3.10-3.13) or an explicit MP=fork, the workers upload
nothing. With spawn or forkserver (the 3.14 default), the worker profile is complete:
`<module> ; spawn_main ; _main ; BaseProcess._bootstrap ; BaseProcess.run ; _process_worker ; _process_chunk ; task ; worker_burn`
Output is in mp_pool-3.12.txt. Run:

    EXTRA_DOCKER_ARGS="-e MP=" ~/signal-bug-hunt/artifacts/harness/run.sh 3.12 OUT mp_pool.py        # default (fork): no 'worker' series
    EXTRA_DOCKER_ARGS="-e MP=spawn" ~/signal-bug-hunt/artifacts/harness/run.sh 3.12 OUT mp_pool.py   # 'worker' series present

Total CPU numbers vary from run to run: the burn loops use wall time, and the host is shared.

## Reproduction counts

- child_configure.py: 10/10 FAIL on 3.12 (5 CTimer + 5 ITimer, repeat-3.12.txt), 6/6 FAIL on 3.14 (3+3,
  repeat-3.14.txt), and 1/1 FAIL for each of 3.10, 3.11 and 3.13 x CTimer/ITimer (run-*.txt). PySpy: PASS on 3.10-3.14.
- child_leak.py: 2/2 on 3.12 CTimer (with and without shutdown() in the child).
- mp_pool.py: fork 2/2 (3.12 default, 3.14 MP=fork) no worker series; spawn 2/2 and forkserver 1/1 worker series present.
