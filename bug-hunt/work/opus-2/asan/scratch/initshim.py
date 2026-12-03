import os, socket, subprocess, sys, time
sys.path.insert(0, '/work/tools')
import pprofsink, pyroscope
IMPL = os.environ.get('IMPL', 'Signal')
s = socket.socket(); s.bind(('127.0.0.1', 0)); PORT = s.getsockname()[1]; s.close()
OUT = '/tmp/p'
sink = subprocess.Popen([sys.executable, '-I', '/work/tools/pprofsink.py', 'serve', str(PORT), OUT]); time.sleep(1)
kw = dict(signal_timer=pyroscope.SignalTimer.CTimer) if IMPL == 'Signal' else {}
assert pyroscope.configure(application_name='x', server_address='http://127.0.0.1:%d' % PORT, upload_interval=1,
                           cpu_implementation=getattr(pyroscope.ProfilerImplementation, IMPL), **kw)

class Node:
    def __init__(self):
        x = 0
        for i in range(300):
            x += i

def make():
    for _ in range(1000):
        Node()

end = time.time() + 6
while time.time() < end:
    make()
time.sleep(1.5); pyroscope.shutdown(); time.sleep(0.5); sink.terminate(); sink.wait()
agg, n = pprofsink.decode_dir(OUT, with_lines=True, name_filter='process_cpu')
tot = sum(agg.values())
for (_, k), v in agg.most_common(6):
    print('%5.1f%% %s' % (100.0 * v / tot, k))
