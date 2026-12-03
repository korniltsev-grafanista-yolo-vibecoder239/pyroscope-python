"""CTimer samples only threads registered through the threading.Thread hooks.
A thread started with _thread.start_new_thread (as some libraries and C extensions do) burns the same CPU
as a threading.Thread, but gets no samples at all with the default Linux timer (CTimer)."""
import _thread, os, socket, subprocess, sys, threading, time
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import pprofsink, pyroscope
IMPL = os.environ.get('IMPL', 'Signal'); TIMER = os.environ.get('SIGNAL_TIMER', 'CTimer')
s = socket.socket(); s.bind(('127.0.0.1', 0)); PORT = s.getsockname()[1]; s.close()
sink = subprocess.Popen([sys.executable, '-I', os.path.join(HERE, 'pprofsink.py'), 'serve', str(PORT), '/tmp/p']); time.sleep(1)
kw = dict(signal_timer=getattr(pyroscope.SignalTimer, TIMER)) if IMPL == 'Signal' else {}
assert pyroscope.configure(application_name='r004', server_address='http://127.0.0.1:%d' % PORT, upload_interval=1,
                           cpu_implementation=getattr(pyroscope.ProfilerImplementation, IMPL), **kw)
cpu = {}
def burn(tag, done):
    t = time.thread_time()
    while time.thread_time() - t < 2:
        sum(i for i in range(100))
    cpu[tag] = time.thread_time() - t
    done.set()
def via_threading(): burn('threading_thread', d1)
def via_low_level(): burn('low_level_thread', d2)
d1, d2 = threading.Event(), threading.Event()
threading.Thread(target=via_threading).start()
_thread.start_new_thread(via_low_level, ())
d1.wait(); d2.wait(); time.sleep(1.5)
pyroscope.shutdown(); time.sleep(0.5); sink.terminate(); sink.wait()
agg, n = pprofsink.decode_dir('/tmp/p', name_filter='process_cpu')
w = {'threading_thread': 0, 'low_level_thread': 0}
for (_, k), v in agg.items():
    for tag, fn in (('threading_thread', 'via_threading'), ('low_level_thread', 'via_low_level')):
        if (';%s;burn' % fn) in k + ';' or k.endswith(';%s;burn' % fn) or ('%s;burn' % fn) in k:
            w[tag] += v
for tag in w:
    print('%s impl=%s timer=%s %-17s thread_cpu=%.2fs sampled=%.2fs' % (sys.version.split()[0], IMPL, TIMER if IMPL == 'Signal' else '-', tag, cpu[tag], w[tag] / 1e9))
for (_, k), v in agg.most_common(5):
    print('    %10d %s' % (v, k))
