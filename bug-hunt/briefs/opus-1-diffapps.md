# opus-1 subagent: diffapps (TOPIC=diffapps)

Read /home/user/signal-bug-hunt/briefs/opus-1-common.md first and follow it. Hard deadline 2026-12-03T05:30Z; stop new
angles at 05:10Z, then only confirm reproducers and write FINDING.md. Everything written by 05:20Z. You have about
45 minutes, so be fast: reuse the existing harness and do not build anything heavy.

Reuse: wheels ~/signal-bug-hunt/artifacts/wheels-6efc471/, capture harness and decoder ~/signal-bug-hunt/artifacts/harness/
(README.md there; run.sh runs a workload in python:3.X-slim with --network none and decodes uploads into complete
root-to-leaf stacks). Third-party packages: pip download on the host into ~/.cache/opus-1-diffapps/pkgs (downloading is
fine, posting is not), install in the container with pip install --no-index --find-links. Also look at how
~/signal-bug-hunt/work/opus-1/interplay/002-gevent-green-thread-exit-stops-ctimer/boot.py and run.sh do this.

## Already found (do not re-report): see ~/signal-bug-hunt/status/opus-1.md "Confirmed findings" (e.g. non-threading threads not
sampled under CTimer, short threads, deep stacks > 256, 3.13 __init__ shim frame, freed code objects, gevent green thread exit,
foreign SIGPROF, ITimer host undercount ~0.6 on this VMware host which is NOT a bug).

## Hunting focus: differential testing Signal vs PySpy on realistic application stacks
Write small but realistic CPU-heavy workloads using popular libraries whose hot paths go through C/Rust extensions that
call back into Python or that generate code: jinja2 template rendering (compiled templates, custom filenames),
pydantic v2 validators (pydantic-core Rust calling Python validators), dataclasses / attrs generated __init__ (exec-generated code
with synthetic filenames), json with object_hook / default callbacks, re.sub with a Python replacement function, asyncio with
uvloop (C event loop calling Python callbacks), functools.lru_cache / cached_property wrappers, and a threaded wsgiref or
http.server workload served to an in-container client. For each workload, run Signal CTimer, Signal ITimer and PySpy on 3.12 and
3.14 (then 3.10 for any difference), and compare the normalized share of each complete root-to-leaf stack (function name, file,
line). Flag any stack that Signal reports but PySpy does not (or vice versa) with a share difference well beyond sampling noise,
any frame name/file that differs, any garbage string, or any order difference. Then confirm each difference against the workload's
known structure (CPython's own traceback.extract_stack at the hot spot) before reporting.
Write each reproduced finding as ~/signal-bug-hunt/work/opus-1/diffapps/NNN-slug/FINDING.md with scripts per the common rules.
