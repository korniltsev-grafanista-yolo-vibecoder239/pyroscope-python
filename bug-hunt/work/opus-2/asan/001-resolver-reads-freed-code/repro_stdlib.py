"""Same bug without any exec() in user code: stdlib namedtuple/dataclass build methods with exec() internally;
creating such classes per call (common for dynamic schemas / per-request models) frees their code objects soon after."""
import collections, dataclasses, os, threading, time
import pyroscope
assert pyroscope.configure(application_name='r001b', server_address='http://127.0.0.1:9', upload_interval=60, sample_rate=1000,
                           cpu_implementation=pyroscope.ProfilerImplementation.Signal,
                           signal_timer=getattr(pyroscope.SignalTimer, os.environ.get('SIGNAL_TIMER', 'CTimer')))
stop = threading.Event()
def worker(k):
    i = 0
    while not stop.is_set():
        i += 1
        P = collections.namedtuple('P%d' % i, 'a b c')
        for _ in range(200):
            P(1, 2, 3)._replace(a=4)
        D = dataclasses.make_dataclass('D%d' % i, ['x', 'y'])
        for _ in range(200):
            D(1, 2) == D(1, 2)
        del P, D
ts = [threading.Thread(target=worker, args=(k,)) for k in range(4)]
[t.start() for t in ts]; time.sleep(float(os.environ.get('SECS', '20'))); stop.set(); [t.join() for t in ts]
pyroscope.shutdown()
print('completed without ASAN abort')
