import os, socket, subprocess, sys, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import pprofsink, pyroscope
IMPL = os.environ.get('IMPL', 'Signal'); L = int(os.environ.get('LEN', '5000'))
s = socket.socket(); s.bind(('127.0.0.1', 0)); PORT = s.getsockname()[1]; s.close()
sink = subprocess.Popen([sys.executable, '-I', os.path.join(os.path.dirname(os.path.abspath(__file__)), 'pprofsink.py'), 'serve', str(PORT), '/tmp/p']); time.sleep(1)
kw = dict(signal_timer=pyroscope.SignalTimer.CTimer) if IMPL == 'Signal' else {}
assert pyroscope.configure(application_name='x', server_address='http://127.0.0.1:%d' % PORT, upload_interval=1,
                           cpu_implementation=getattr(pyroscope.ProfilerImplementation, IMPL), **kw)
name = 'f' + 'x' * (L - 1)
ns = {}
exec('def %s():\n    t = __import__("time").thread_time()\n    while __import__("time").thread_time() - t < 3: pass\n' % name, ns)
def caller():
    ns[name]()
caller()
time.sleep(1.5); pyroscope.shutdown(); time.sleep(0.5); sink.terminate(); sink.wait()
agg, n = pprofsink.decode_dir('/tmp/p', name_filter='process_cpu')
tot = sum(agg.values())
for (_, k), v in agg.most_common(4):
    print('%5.1f%% %s' % (100.0 * v / tot, k.replace(name, 'f<x*%d>' % (L - 1))))
