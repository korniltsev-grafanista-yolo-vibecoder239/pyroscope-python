import os, socket, subprocess, sys, time
sys.path.insert(0, '/work/tools')
import pprofsink, pyroscope
TIMER = os.environ.get('SIGNAL_TIMER', 'CTimer'); BURN = float(os.environ.get('BURN', '0.5')); N = int(os.environ.get('N', '10'))
s = socket.socket(); s.bind(('127.0.0.1', 0)); PORT = s.getsockname()[1]; s.close()
OUT = '/tmp/p'
sink = subprocess.Popen([sys.executable, '-I', '/work/tools/pprofsink.py', 'serve', str(PORT), OUT]); time.sleep(1)
def burn_cpu(sec):
    t = time.thread_time()
    while time.thread_time() - t < sec:
        sum(i for i in range(100))
cpu = 0.0
for i in range(N):
    assert pyroscope.configure(application_name='r', server_address='http://127.0.0.1:%d' % PORT, upload_interval=int(os.environ.get('UI', '10')),
                               cpu_implementation=pyroscope.ProfilerImplementation.Signal, signal_timer=getattr(pyroscope.SignalTimer, TIMER), sample_rate=int(os.environ.get('RATE', '100')))
    t = time.thread_time(); burn_cpu(BURN); cpu += time.thread_time() - t
    if os.environ.get('SLEEP'): time.sleep(float(os.environ['SLEEP']))
    assert pyroscope.shutdown()
time.sleep(0.5); sink.terminate(); sink.wait()
agg, n = pprofsink.decode_dir(OUT, name_filter='process_cpu')
tot = sum(agg.values())
print('timer=%s cycles=%d burn_cpu=%.2fs sampled=%.2fs ratio=%.2f pushes=%d' % (TIMER, N, cpu, tot / 1e9, tot / 1e9 / cpu, n))
for (_, k), v in agg.most_common(4): print('   %d %s' % (v, k))
