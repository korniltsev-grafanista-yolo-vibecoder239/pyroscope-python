# Many threads create / run / destroy subinterpreters while the Signal profiler samples at a high rate.
# env: SIGNAL_TIMER=CTimer|ITimer|none  SECS  NTHREADS  SAMPLE_RATE  MODE=plain|threads|legacy
import os, sys, threading, time, traceback
TIMER = os.environ.get('SIGNAL_TIMER', 'CTimer'); SECS = float(os.environ.get('SECS', '10'))
NT = int(os.environ.get('NTHREADS', '4')); RATE = int(os.environ.get('SAMPLE_RATE', '1000'))
MODE = os.environ.get('MODE', 'plain')
try:
    import _interpreters as I  # 3.13+
except ImportError:
    import _xxsubinterpreters as I  # 3.12
def create():
    if MODE == 'legacy':
        try:
            return I.create('legacy')
        except TypeError:
            return I.create(isolated=False)
    return I.create()
def run(iid, src):
    if hasattr(I, 'run_string'):
        r = I.run_string(iid, src)
    else:
        r = I.exec(iid, src)
    if r is not None:
        raise RuntimeError(str(r))
SRC_PLAIN = '''
def sub_hot(n):
    x = 0
    for i in range(n): x += i
    return x
exec("def dyn_%d():\\n    return sub_hot(20000)\\n" % 1)
for _ in range(5): dyn_1()
import json, re
json.dumps({"a": [1, 2, 3]}); re.compile("a+b")
'''
SRC_THREADS = SRC_PLAIN + '''
import threading
def tw():
    sub_hot(30000)
ts = [threading.Thread(target=tw) for _ in range(2)]
for t in ts: t.start()
for t in ts: t.join()
'''
SRC = SRC_THREADS if MODE == 'threads' else SRC_PLAIN
if TIMER != 'none':
    import pyroscope
    ok = pyroscope.configure(application_name='subi', server_address='http://127.0.0.1:1', sample_rate=RATE,
        cpu_implementation=pyroscope.ProfilerImplementation.Signal,
        signal_timer=getattr(pyroscope.SignalTimer, TIMER), upload_interval=1)
    print('configure ->', ok, flush=True)
counts = [0] * NT; errs = []
end = time.time() + SECS
def worker(k):
    while time.time() < end:
        try:
            iid = create()
            run(iid, SRC)
            I.destroy(iid)
            counts[k] += 1
        except Exception as e:
            errs.append(repr(e)[:200])
            time.sleep(0.01)
ths = [threading.Thread(target=worker, args=(k,)) for k in range(NT)]
for t in ths: t.start()
x = 0
while time.time() < end: x += 1
for t in ths: t.join()
print('cycles', counts, 'errors', len(errs), errs[:3], flush=True)
if TIMER != 'none':
    pyroscope.shutdown()
print('DONE OK', flush=True)
