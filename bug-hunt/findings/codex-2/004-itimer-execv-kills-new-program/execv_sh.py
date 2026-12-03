# Same, exec into a non-Python program (a shell loop), e.g. a launcher script that execs the real service.
import os, sys
import pyroscope
pyroscope.configure(app_name="execv", server_address="http://127.0.0.1:9", sample_rate=100, upload_interval=10,
    cpu_implementation=pyroscope.ProfilerImplementation.Signal, signal_timer=pyroscope.SignalTimer.ITimer)
x = 0
for i in range(2_000_000): x += i
os.execv("/bin/sh", ["sh", "-c", "i=0; while [ $i -lt 300000 ]; do i=$((i+1)); done; echo exec-ed shell finished OK"])
