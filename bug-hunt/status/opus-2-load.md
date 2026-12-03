opus-2-load sub-hunter (updated 2026-12-03T04:24:39Z). Work dir /home/user/signal-bug-hunt/work/opus-2/load/
Candidates: 001 ITimer undercount, 002 CTimer misses _thread/native threads, 003 CTimer drops per-thread sub-period remainder
(short-lived threads / ThreadingHTTPServer invisible), 004 gil_only ignored by Signal, 005 shutdown discards ring backlog under load,
006 freed code objects resolved as other functions. Details in notes.md.
opus-2-load: FINISHED 2026-12-03T04:31:40Z; 6 candidates in work/opus-2/load (001-006), summary at top of notes.md
opus-2-load update 2026-12-03T04:42:02Z: added 008 (RLIMIT_SIGPENDING exhaustion, low) and 009 (SIGPROF-masked thread CPU misattributed with ITimer / dropped with CTimer). Stopping.
opus-2-load 2026-12-03T04:47:01Z: coordinator angles (ITimer fairness, non-dividing rates, blocked-then-wake, window timestamps) checked, no new bug. Done.
