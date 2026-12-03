<!-- opus-1 finding 015-foreign-sigprof-counted-as-samples-or-steals-handler, promoted from ~/signal-bug-hunt/work/opus-1/interplay/001-foreign-sigprof-inflates-or-kills-profile (found by subagent opus-1-interplay) -->

# 001: SIGPROF from another in-process sampler (setitimer(ITIMER_PROF)) is counted as Signal CPU samples: CTimer profile reports ~8x the real CPU; a SIGPROF handler installed after configure() silently empties the profile

Severity: wrong-profile (sample weights inflated 7-8x) / missing-profile (silently empty). Found by opus-1-interplay.
Affected: Signal CTimer (main bug) and ITimer; CPython 3.10, 3.11, 3.12, 3.13, 3.14 (every version tried).
PySpy is not affected (3.75-4.07 s reported for 4.00 s). Commit main 6efc471, wheels ~/signal-bug-hunt/artifacts/wheels-6efc471/.

## Interplay scenario
Other in-process sampling profilers and timing tools (statprof as used by Mercurial, vmprof, plop, gperftools
libprofiler loaded by a C extension, ad hoc `signal.setitimer(signal.ITIMER_PROF, ...)` code) arm
setitimer(ITIMER_PROF) and handle SIGPROF. sp1.py does exactly that at 1000 Hz while burning 4.00 s of
process CPU (measured with time.process_time) in `work -> burn`, single thread, pyroscope at the default 100 Hz.
- SP=itimer_only: the app arms ITIMER_PROF after pyroscope.configure() (no own handler).
- SP=before: the app installs a Python SIGPROF handler and arms ITIMER_PROF, then pyroscope.configure().
- SP=after: pyroscope.configure() first, then the app installs its SIGPROF handler and arms ITIMER_PROF.
- SP=none: baseline.

## Reproduce
    ~/signal-bug-hunt/findings/opus-1/015-foreign-sigprof-counted-as-samples-or-steals-handler/run.sh 3.12   # or any of 3.10 3.11 3.12 3.13 3.14
(runs the harness ~/signal-bug-hunt/artifacts/harness/run.sh in python:3.X-slim --network none; ~2 min per version;
decoded profiles under ~/.cache/opus-1-interplay/repro001/<cfg>/decoded.txt)

## Observed (3.12, decoded upload grand totals in ns; real CPU in work() is 4.00 s in every row)
    impl=signal ctimer SP=none         3.99 s   (correct)
    impl=signal ctimer SP=itimer_only 31.09 s   (7.8x)
    impl=signal ctimer SP=before      32.88 s   (8.2x); app handler got 1 call instead of ~3000 (pyroscope replaced it)
    impl=signal ctimer SP=after        0    s   (no samples uploaded at all, no warning); app handler 3737 calls
    impl=signal itimer SP=itimer_only 27.20 s   (6.8x)
    impl=pyspy        SP=before        4.07 s   (correct); app handler 3104 calls
Full stacks are the expected ones, only weights are wrong, e.g. SP=before CTimer:
    16160000000 51.5%  <module> (/w/sp1.py:29) ; work (/w/sp1.py:18) ; burn (/w/sp1.py:13)
    14970000000 47.7%  <module> (/w/sp1.py:29) ; work (/w/sp1.py:18) ; burn (/w/sp1.py:12)
vs SP=none CTimer:
     2070000000 52.0%  <module> (/w/sp1.py:29) ; work (/w/sp1.py:18) ; burn (/w/sp1.py:13)
     1840000000 46.2%  <module> (/w/sp1.py:29) ; work (/w/sp1.py:18) ; burn (/w/sp1.py:12)
Other versions, CTimer (SP=itimer_only unless noted): 3.10 27.76 s, 3.11 (SP=before) 28.33 s, 3.13 29.67 s, 3.14 28.89 s;
3.14 SP=after: 0 s.
Reproduced: CTimer inflation in 8/8 runs (3.10-3.14), SP=after empty profile 3/3 runs (3.12 x2, 3.14).

## Expected
CTimer samples only come from the per-thread POSIX timers pyroscope created; the profile should show ~4 s of CPU
regardless of other SIGPROF sources (the code comment even notes the distinction). Losing the SIGPROF handler
to a later owner should at least be detectable (warning / documented contract); today it is silent and undocumented
(README and AGENTS.md only document the SIGSEGV/SIGBUS ownership contract).

## Root cause (hypothesis, from code reading)
rust/src/signal_sampler.rs:24-40 signal_handler/sample_count: every SIGPROF is unwound and recorded; si_code ==
SI_TIMER only selects the overrun count, any other si_code (SI_KERNEL from ITIMER_PROF, SI_USER/SI_TKILL from
kill/tgkill) is recorded as 1 full sampling period (10 ms at 100 Hz). In CTimer mode the handler could drop
non-SI_TIMER signals (or check si_value / timer id against its own timers). ITimer mode cannot tell its own
ITIMER_PROF ticks from the app's after the app re-arms the single process-wide timer at another interval.
rust/crates/signal-timer/src/lib.rs:35-56 SignalHandler::install replaces any existing SIGPROF action without
chaining or warning (SP=before loses the app's handler); a later sigaction by the app replaces pyroscope's and
nothing notices (SP=after).

## Addendum (04:34Z): ITimer silently stops when the app disarms ITIMER_PROF
sp1.py SP=disarm: after pyroscope.configure() the app calls signal.setitimer(signal.ITIMER_PROF, 0, 0) (what another
sampler's stop()/cleanup does). 3.12 Signal ITimer: grand total 0 (no samples for 4.00 s CPU, no warning);
CTimer: 3.98 s (unaffected). Command:
    PYRO_TIMER=itimer EXTRA_DOCKER_ARGS="-e SP=disarm" ~/signal-bug-hunt/artifacts/harness/run.sh 3.12 ~/.cache/opus-1-interplay/repro001/disarm ~/signal-bug-hunt/findings/opus-1/015-foreign-sigprof-counted-as-samples-or-steals-handler/sp1.py
(sp1.py line numbers in the stacks above shifted by 2 lines after adding this mode: work() is now called from line 31.)

## Addendum (04:37Z): real-world reproduction with vmprof 0.6.0 (SIGPROF + ITIMER_PROF sampler), Signal CTimer 100 Hz
vmp1.py runs vmprof.enable(period=0.001) and pyroscope in either order around 4.00 s of CPU (1/1 run each):
    3.10 ORDER=vmprof_first:    pyroscope reports 29.22 s; vmprof output 149 bytes (header only: vmprof lost its handler)
    3.10 ORDER=pyroscope_first: pyroscope reports 0 s (empty profile);  vmprof output 139451 bytes (works)
    3.12 ORDER=vmprof_first:    pyroscope reports 28.49 s; vmprof output 149 bytes
    3.12 ORDER=pyroscope_first: pyroscope reports 0 s;                 vmprof output 150240 bytes
    3.11 ORDER=vmprof_first:    pyroscope reports 30.05 s; vmprof output 149 bytes (04:36Z rerun of the documented command)
Needs the vmprof (+requests/six deps) wheels in ~/.cache/opus-1-interplay/pkgs (present; vmprof has no cp313+ wheels).
    EXTRA_DOCKER_ARGS="-v $HOME/.cache/opus-1-interplay/pkgs:/pkgs:ro -e ORDER=vmprof_first" ~/signal-bug-hunt/artifacts/harness/run.sh 3.12 ~/.cache/opus-1-interplay/repro001/vmp ~/signal-bug-hunt/findings/opus-1/015-foreign-sigprof-counted-as-samples-or-steals-handler/vmp1.py
(the "could not load libunwind" line is vmprof's optional native mode and unrelated.)

## Coordinator verification (opus-1)

Re-ran run.sh 3.13 at ~04:18Z: 4.00 s CPU in work(); CTimer SP=none 3.98 s (correct), SP=itimer_only 27.85 s (7.0x), SP=before 30.35 s (7.6x, app handler 1 hit), SP=after 0 s (empty, app handler 2490 hits); ITimer SP=itimer_only 24.05 s; PySpy 4.08 s. Reproduced 1/1 by coordinator (subagent 8/8 + 3/3). Possible overlap with codex-2's focus (apps installing their own SIGPROF handlers / setitimer). The 'handler installed after configure() empties the profile' part is a handler-ownership issue for SIGPROF, which AGENTS.md does not list as a caller precondition (it covers only SIGSEGV/SIGBUS); the CTimer weight inflation from non-SI_TIMER SIGPROF is independent of handler ownership. (Write-up re-synced at ~04:50Z to include the subagent's later addenda, which were not re-run by the coordinator.)

Commit tested: main 6efc471 (wheels ~/signal-bug-hunt/artifacts/wheels-6efc471). Reproducer scripts: ~/signal-bug-hunt/findings/opus-1/015-foreign-sigprof-counted-as-samples-or-steals-handler/.
