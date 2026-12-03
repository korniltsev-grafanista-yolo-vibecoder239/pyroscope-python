# opus-2 sub-hunt: ASAN integration baseline (topic: asan)

Read /home/user/signal-bug-hunt/briefs/opus-2-common.md first and follow it. Your work dir: /home/user/signal-bug-hunt/work/opus-2/asan/

Goal: run the Go integration test suite (integration-test/, see asan.md and the Makefile asan/* targets) with -profiler=signal
under ASAN as a baseline, and then extend it to find ASAN reports, crashes, hangs and flaky failures in the signal profiler.

Steps:
- Check /home/user/signal-bug-hunt/artifacts/ for an ASAN image/wheel first (and the BUILDING- lock files). Else build
  make asan/image and make asan/wheel for ASAN_PYTHON_REF=3.14 (and later 3.10, the oldest supported, and 3.12). Record in artifacts README
  (docker image tag + wheel path). Use CARGO_BUILD_JOBS=4 style limits where the Dockerfile allows.
- Run make asan/test PROFILER=signal (go on PATH from /home/user/throwaway-pr285-tstate-239/go/bin, docker via setpriv).
  Record pass/fail per test. Re-run failing tests several times to separate flaky from deterministic. Any ASAN report, crash or
  hang is a candidate; any assertion failure on the profile shape is a candidate (check whether it also fails with the default profiler
  to tell signal-specific bugs from test problems).
- Then run with -count=5 or more to shake out flakiness, and both timers if the test suite exposes the timer choice (look at the test flags
  and testdata scripts; add a local env/flag in your own worktree if needed).
- Then write extra ASAN stress scripts in the ASAN image: many threads, high sample_rate, thread churn, start/stop/restart cycles,
  long-running deep recursion, generators/coroutines/asyncio, exceptions unwinding, gc pressure, code objects created and freed
  rapidly (exec/compile in loops, lambdas, dynamically created functions deleted right after use) to stress deferred name/line
  resolution against freed code objects, sys.setrecursionlimit with deep stacks.
