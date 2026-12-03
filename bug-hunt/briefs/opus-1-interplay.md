# opus-1 subagent: interplay (TOPIC=interplay)

Read /home/user/signal-bug-hunt/briefs/opus-1-common.md first and follow it. Hard deadline 2026-12-03T05:30Z; stop new
angles at 05:10Z and only confirm reproducers / write FINDING.md after that. Everything written by 05:20Z.
Time is short (about one hour): pick the most promising angles first, reproduce fast.

Reuse what exists: wheels in ~/signal-bug-hunt/artifacts/wheels-6efc471/, capture harness and decoder in
~/signal-bug-hunt/artifacts/harness/ (README.md there; run.sh runs a workload in python:3.X-slim with no network
and decodes every upload into complete root-to-leaf stacks). Third-party packages: download them on the host with
pip download (downloading is fine, posting is not) into ~/.cache/opus-1-interplay/pkgs and install them inside the container
from that directory (pip install --no-index --find-links), since the harness containers run with --network none.

## Hunting focus: profile correctness when other runtime tools change frames or code
Compare the decoded Signal profile (CTimer and ITimer) against ground truth from the workload's known structure and
against PySpy (cpu_implementation=ProfilerImplementation.PySpy) on CPython 3.10-3.14. Wrong frames, wrong order, wrong
lines, frames from another greenlet/task, garbage strings, crashes or lost weight all count.
Angles (most promising first):
- greenlet and gevent (and eventlet if quick): greenlets switch the frame chain under the thread state; do samples show
  the running greenlet's stack, a stale/suspended greenlet's stack, a mix of two greenlets, a truncated stack, or crash?
  CPU-burning greenlets with distinct functions switching often (gevent.sleep(0) / greenlet.switch) give ground truth.
- sys.settrace / sys.setprofile active (debugger/coverage-like), and on 3.12+ sys.monitoring tools (coverage.py with
  the sysmon core, or a minimal sys.monitoring LINE/INSTRUCTION callback that instruments code): are line numbers and
  function names still right in all three LineNo modes (LastInstruction, First, NoLine)? Does the tracer callback frame
  show correctly as the leaf?
- -X perf (3.12+ perf trampoline) and PYTHONPERFSUPPORT=1; -X importtime; python -X dev.
- Cython-compiled or C-extension code calling back into Python (cython is on PyPI; building inside the container needs
  gcc which slim images lack, so prefer a prebuilt wheel that contains Cython-compiled modules, e.g. a package whose
  hot path calls Python callbacks): do the Python frames around the native boundary come out in the right order?
- frame objects materialized and modified from Python: sys._getframe() held across sampling, frame.clear(),
  frame.f_lineno assignment under a tracer (jump), generator frames resumed on a different thread than created,
  tracebacks keeping frames alive after the function returned.
Write each reproduced finding as ~/signal-bug-hunt/work/opus-1/interplay/NNN-slug/FINDING.md with scripts, as in the common rules.
