# Process configures the Signal profiler, burns CPU, then replaces itself with os.execv (restart-in-place pattern).
import os, sys, time
prof = sys.argv[1]; target = sys.argv[2] if len(sys.argv) > 2 else 'python'
if prof == "pyspy":
    import pyroscope
    pyroscope.configure(app_name="x", server_address="http://127.0.0.1:1", sample_rate=100)
elif prof != "none":
    import pyroscope
    pyroscope.configure(app_name='x', server_address='http://127.0.0.1:1', sample_rate=100,
        cpu_implementation=pyroscope.ProfilerImplementation.Signal,
        signal_timer={'ctimer': pyroscope.SignalTimer.CTimer, 'itimer': pyroscope.SignalTimer.ITimer}[prof.split('-')[1]])
t = time.time()
while time.time() - t < 0.3: pass
if os.environ.get('SHUTDOWN_FIRST') == '1' and prof != 'none':
    pyroscope.shutdown()
sys.stdout.flush()
if target == 'python':
    # new image: plain python without pyroscope, burns 1 s CPU
    os.execv(sys.executable, [sys.executable, '-c',
        'import time\nt=time.process_time()\nwhile time.process_time()-t<1.0: pass\nprint("child finished OK")'])
else:
    os.execv('/bin/sh', ['/bin/sh', '-c', 'i=0; while [ $i -lt 300000 ]; do i=$((i+1)); done; echo "sh child finished OK"'])
