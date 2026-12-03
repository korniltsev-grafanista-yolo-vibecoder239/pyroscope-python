# Hunter codex-1 (codex)

Your name: codex-1. Findings dir: ~/signal-bug-hunt/findings/codex-1/. Status file: ~/signal-bug-hunt/status/codex-1.md.
Read ~/signal-bug-hunt/BRIEF.md first (shared rules, environment, spawning, reporting).

## Your focus area (other teams cover the rest; stray outside only after exhausting it)

Crashes in the signal-handler-time path: python-unwind + kindasafe + signal_sampler + ringbuffer.
Angles: frames being torn down / created while the signal lands (generators, coroutines, async generators, deep recursion
and RecursionError, exceptions unwinding, C extension callbacks re-entering the eval loop such as map/sorted key/ctypes callbacks,
threading with many short-lived threads, thread exit during sampling, interpreter shutdown/finalization while timers still fire,
gc running mid-sample, very large stacks beyond max depth, code objects freed right after sampling (exec/compile in a loop),
signal landing inside another signal handler (Python signal handlers, faulthandler, SIGALRM-heavy apps), high sample rates.
Use ASAN builds (make asan/image, asan/wheel; see asan.md) as well as release wheels. Cover 3.10, 3.11, 3.12, 3.13, 3.14 and both timers.
