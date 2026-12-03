"""3.14: a threading.Thread started inside a subinterpreter (concurrent.interpreters) uses that interpreter's own threading
module, which never gets pyroscope's registration hooks, so CTimer never samples it."""
import os, socket, subprocess, sys, threading, time
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import pprofsink, pyroscope
from concurrent import interpreters
TIMER = os.environ.get('SIGNAL_TIMER', 'CTimer')
s = socket.socket(); s.bind(('127.0.0.1', 0)); PORT = s.getsockname()[1]; s.close()
sink = subprocess.Popen([sys.executable, '-I', os.path.join(HERE, 'pprofsink.py'), 'serve', str(PORT), '/tmp/p']); time.sleep(1)
assert pyroscope.configure(application_name='r004b', server_address='http://127.0.0.1:%d' % PORT, upload_interval=1,
                           cpu_implementation=pyroscope.ProfilerImplementation.Signal, signal_timer=getattr(pyroscope.SignalTimer, TIMER))
interp = interpreters.create()
interp.exec('''
import threading, time
def subinterp_burn():
    t = time.thread_time()
    while time.thread_time() - t < 2:
        sum(i for i in range(100))
th = threading.Thread(target=subinterp_burn); th.start(); th.join()
''')
interp.close()
time.sleep(1.5); pyroscope.shutdown(); time.sleep(0.5); sink.terminate(); sink.wait()
agg, n = pprofsink.decode_dir('/tmp/p', name_filter='process_cpu')
w = sum(v for (_, k), v in agg.items() if 'subinterp_burn' in k)
print('python=%s timer=%s subinterpreter thread burned 2.00s, sampled=%.2fs' % (sys.version.split()[0], TIMER, w / 1e9))
for (_, k), v in agg.most_common(4):
    print('    %10d %s' % (v, k))
