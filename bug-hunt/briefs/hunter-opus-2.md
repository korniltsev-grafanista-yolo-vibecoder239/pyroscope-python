# Hunter opus-2 (claude)

Your name: opus-2. Findings dir: ~/signal-bug-hunt/findings/opus-2/. Status file: ~/signal-bug-hunt/status/opus-2.md.
Read ~/signal-bug-hunt/BRIEF.md first (shared rules, environment, spawning, reporting).

## Your focus area (other teams cover the rest; stray outside only after exhausting it)

Missing profiles and cross-version / environment edge cases: samples lost under load (many threads, high sample_rate, GIL contention,
gil_only=True vs False, oncpu True/False semantics), threads that never get sampled, threads blocked in C, idle vs busy,
long upload_interval vs short, very high CPU parallelism, profiles with zero samples uploaded or no upload at all,
musllinux wheel (docker/wheel-musllinux.Dockerfile, alpine python), arm64 under qemu (docker --platform linux/arm64; slow, use sparingly),
free-threaded builds 3.13t/3.14t (does the profiler refuse cleanly or crash?), unsupported versions (3.9, 3.15) refusing cleanly,
Python built with/without --enable-shared, statically linked python (python:*-slim images are shared; also try a static build or
uv/python-build-standalone python), and the integration test suite with -profiler=signal under ASAN as a baseline.
