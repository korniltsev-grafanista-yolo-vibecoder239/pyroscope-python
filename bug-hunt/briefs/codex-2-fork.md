# codex-2 sub-hunt: fork (TOPIC=fork)

Read ~/signal-bug-hunt/briefs/codex-2-common.md first and follow it.

Focus: process fork behaviour of the Signal profiler, CPython 3.10-3.14, both CTimer and ITimer.
Read how the profiler handles fork first (grep for fork / at_fork / register_at_fork / pthread_atfork in rust/src,
rust/crates/signal-timer, python/pyroscope/__init__.py) and decide what the documented/intended behaviour in the child is.
Angles:
- os.fork() while sampling at high rate (1000 Hz, many busy threads): child crash, hang, deadlock (resolver thread
  or ring-buffer lock held at fork, allocator locks), child getting SIGPROF without a handler state, etc. Loop it
  hundreds of times to catch races.
- fork from a non-main thread; fork then exec; fork child that calls configure() again; fork child that calls shutdown();
  parent profile after children exit (are parent samples lost, does parent keep sampling?).
- multiprocessing with fork, spawn, forkserver start methods; concurrent.futures ProcessPoolExecutor; subprocess with
  preexec_fn. Do children inherit timers (ITimer is inherited? CTimer timers are not), does the child upload garbage,
  duplicate the parent's samples, or hang at exit?
- Parent and child profiles: decode both uploads and compare against expected stacks/weights.
