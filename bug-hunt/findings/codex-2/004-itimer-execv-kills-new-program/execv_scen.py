# Self re-exec (os.execv) while the Signal profiler runs, without shutdown().
import os, sys, time
import pyroscope
timer = sys.argv[1]
pyroscope.configure(app_name="execv", server_address="http://127.0.0.1:9", sample_rate=100, upload_interval=10,
    cpu_implementation=pyroscope.ProfilerImplementation.Signal,
    signal_timer={'ctimer': pyroscope.SignalTimer.CTimer, 'itimer': pyroscope.SignalTimer.ITimer}[timer])
x = 0
for i in range(2_000_000): x += i
sys.stdout.flush()
child = "import time\nx=0\nt=time.process_time()\nwhile time.process_time()-t<1.0: x+=1\nprint('exec-ed program finished OK')"
os.execv(sys.executable, [sys.executable, "-c", child])
