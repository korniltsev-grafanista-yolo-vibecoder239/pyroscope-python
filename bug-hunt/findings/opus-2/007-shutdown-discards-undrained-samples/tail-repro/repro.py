"""Samples still in the signal ring buffer when shutdown() is called are never resolved or uploaded (and not counted).

MODE=tail:    one thread, N sessions of configure(); burn BURN s of thread CPU; [sleep SLEEP]; shutdown().
              Expected sampled weight ~= burned CPU (minus <=1 period per session for CTimer phase).
MODE=backlog: NTHREADS threads burn CPU; one session of SECS seconds; shutdown() is called while they still burn.
              Expected sampled + [dropped: *] weight ~= CPU consumed while the session was active.
"""
import os, socket, subprocess, sys, threading, time
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import pprofsink, pyroscope
MODE = os.environ.get('MODE', 'tail'); TIMER = os.environ.get('SIGNAL_TIMER', 'CTimer'); RATE = int(os.environ.get('RATE', '1000'))
s = socket.socket(); s.bind(('127.0.0.1', 0)); PORT = s.getsockname()[1]; s.close()
OUT = '/tmp/p'
sink = subprocess.Popen([sys.executable, '-I', os.path.join(HERE, 'pprofsink.py'), 'serve', str(PORT), OUT]); time.sleep(1)
def configure():
    assert pyroscope.configure(application_name='r003', server_address='http://127.0.0.1:%d' % PORT, upload_interval=1, sample_rate=RATE,
                               cpu_implementation=pyroscope.ProfilerImplementation.Signal, signal_timer=getattr(pyroscope.SignalTimer, TIMER))
def burn_cpu(sec):
    t = time.thread_time()
    while time.thread_time() - t < sec:
        sum(i for i in range(100))
expected = 0.0
if MODE == 'tail':
    N = int(os.environ.get('N', '100')); BURN = float(os.environ.get('BURN', '0.02')); SLEEP = float(os.environ.get('SLEEP', '0'))
    for i in range(N):
        configure()
        t = time.thread_time(); burn_cpu(BURN); expected += time.thread_time() - t
        if SLEEP: time.sleep(SLEEP)
        assert pyroscope.shutdown()
    desc = 'tail N=%d BURN=%.3f SLEEP=%.3f' % (N, BURN, SLEEP)
else:
    NT = int(os.environ.get('NTHREADS', '8')); SECS = float(os.environ.get('SECS', '3')); stop = threading.Event()
    import hashlib
    data = b'x' * (1 << 20)
    def worker():
        # hashlib releases the GIL for large buffers, so all threads burn CPU in parallel
        while not stop.is_set():
            hashlib.sha256(data).digest()
    ts = [threading.Thread(target=worker) for _ in range(NT)]
    [t.start() for t in ts]; time.sleep(0.5)
    configure(); t0 = time.process_time(); time.sleep(SECS)
    if os.environ.get('DRAIN_FIRST'):
        # control: stop the CPU load, give the 10 ms drain loop time to empty the ring, then shut down
        stop.set(); [t.join() for t in ts]; expected = time.process_time() - t0; time.sleep(float(os.environ['DRAIN_FIRST']))
        assert pyroscope.shutdown()
    else:
        expected = time.process_time() - t0
        assert pyroscope.shutdown()
        stop.set(); [t.join() for t in ts]
    desc = 'backlog NTHREADS=%d SECS=%.1f DRAIN_FIRST=%s' % (NT, SECS, os.environ.get('DRAIN_FIRST', ''))
time.sleep(0.5); sink.terminate(); sink.wait()
agg, n = pprofsink.decode_dir(OUT, name_filter='process_cpu')
tot = sum(agg.values()); dropped = {k: v for (_, k), v in agg.items() if k.startswith('[dropped')}
print('%s timer=%s rate=%d expected_cpu=%.2fs reported=%.2fs (incl. dropped %.2fs) ratio=%.2f pushes=%d dropped=%s' % (
    desc, TIMER, RATE, expected, tot / 1e9, sum(dropped.values()) / 1e9, tot / 1e9 / expected, n, dropped))
