# opus-2 sub-hunt: environment matrix (topic: envmatrix)

Read /home/user/signal-bug-hunt/briefs/opus-2-common.md first and follow it. Your work dir: /home/user/signal-bug-hunt/work/opus-2/envmatrix/

Goal: crashes, hangs, unclean refusals or broken profiles of the signal profiler across Python builds and libc.
Use a simple CPU-bound workload with known stacks (e.g. main -> a -> b -> busy loop, and a worker thread) and decode the uploaded pprof
(local ingest server saving bodies) to check complete stacks, names, files, lines and weights in every environment.

Angles:
- musllinux wheel: build with docker/wheel-musllinux.Dockerfile (Makefile musllinux/amd64) from main 6efc471, put it in
  /home/user/signal-bug-hunt/artifacts/ with a README line; run on python:3.10..3.14-alpine images (pull them). Both timers.
  (CTimer uses timer_create with SIGEV_THREAD_ID; check musl behaviour.) Check thread ids/names, kindasafe on musl.
- free-threaded builds 3.13t / 3.14t (e.g. uv python install 3.13t 3.14t inside a container or on the host under ~/.cache, or
  python-build-standalone freethreaded builds): does configure() with Signal refuse cleanly (clear error, no crash, no hang),
  or does it crash/produce garbage? Is the wheel even installable (abi tag)? Try building from source for 3.14t if needed.
- unsupported versions 3.9 (python:3.9-slim) and 3.15 (local python:3.15.2-slim, host ~/.local/bin/python3.15): clean refusal with
  Signal implementation? does the fallback / error message match docs? does the process keep running and shutdown cleanly?
- python-build-standalone / uv-managed Pythons (statically linked libpython, no libpython.so): uv python install 3.10..3.14 in a
  container (e.g. debian slim base + uv) and run the glibc wheel. Does symbol/offset discovery work (_PyRuntime lookup etc.)?
- CPython built with and without --enable-shared (python:*-slim is shared; build a static one from source in a container for at
  least one version, e.g. 3.12 and 3.14, or use pbs). Debug builds (--with-pydebug) if cheap: does it refuse or work?
- Python embedded via a custom launcher if cheap; PIE vs non-PIE.
Prioritise: musl + free-threaded + pbs static first. Verify every case actually profiles correctly, not only that it does not crash.
