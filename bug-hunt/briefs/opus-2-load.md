# opus-2 sub-hunt: load / missing samples (topic: load)

Read /home/user/signal-bug-hunt/briefs/opus-2-common.md first and follow it. Your work dir: /home/user/signal-bug-hunt/work/opus-2/load/

Goal: find samples lost or misattributed by the signal profiler under load, on glibc python:3.10..3.14 slim images
(local images python:3.10.22-slim, 3.11.18, 3.12.16, 3.13.18, 3.14.10), CTimer and ITimer.

Step 0: get a manylinux x86_64 wheel of main 6efc471 (check artifacts/ first; else build via the Makefile linux/amd64 target
or docker/wheel.Dockerfile, put it in artifacts/ with a README line). Write a small local ingest server that saves every
upload body + query string (name, from, until, sampleRate, spyName) to disk, and a decoder that prints full stacks with values.

Angles (measure expected samples = thread CPU time x sample_rate for oncpu=True, or wall time x rate for oncpu=False; compare to PySpy baseline):
- many threads (50, 200, 1000) all busy; few busy + many idle; threads created and exiting rapidly during sampling
- high sample_rate (500, 1000, 5000, 10000) and low (1, 7); check sampleRate reported in upload matches; check weights/units
- GIL contention: N CPU-bound pure-Python threads; gil_only=True vs False; check that gil_only=True samples only the GIL holder
  and gil_only=False semantics match docs/README; threads blocked in C (time.sleep, select, lock.acquire, socket recv, hashlib on big
  buffers which releases the GIL, numpy-free C loops) with oncpu=True vs oncpu=False: are they counted or dropped as documented?
- idle vs busy: idle process should produce no CPU samples with oncpu=True; with oncpu=False it should produce wall samples
- upload_interval short (1s) vs long (60s+): do samples across interval boundaries get lost/duplicated? total across uploads must match
- zero-sample intervals: does it upload an empty profile, nothing, or garbage? last partial interval at shutdown/stop: is it flushed?
- main thread vs non-main threads; threads started before configure() vs after; threading vs _thread.start_new_thread
- very high CPU parallelism: 16+ CPU busy threads with gil_only=False, multiprocessing children not profiled (expected) etc.
- ring buffer overflow: does it drop silently? is the loss visible? (look at rust/crates/ringbuffer and rust/src/signal_sampler.rs)
Report only reproduced discrepancies beyond documented tolerance, with numbers.
