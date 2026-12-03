# CTimer thread-hook robustness scenarios (SCEN env). Each scenario burns a known amount of thread CPU time
# in uniquely named functions so the decoded profile can be compared against expected complete stacks.
import os, sys, time, atexit, warnings
warnings.simplefilter('ignore')
SCEN = os.environ['SCEN']
import threading
def burn(sec):
    t_end = time.thread_time() + sec
    while time.thread_time() < t_end: pass
def w_early(): burn(0.6)
early = None
if SCEN == 'pre_import':
    # thread started before pyroscope is imported, still running at configure
    early = threading.Thread(target=lambda: (time.sleep(0.3), w_early()), name='early'); early.start()
import pyroscope, pyroenv

if SCEN == 'replace_class':
    # a library replaces threading.Thread with its own subclass before configure()
    Orig = threading.Thread
    class LibThread(Orig):
        pass
    threading.Thread = LibThread
if SCEN == 'settrace':
    def tr(frame, event, arg): return tr
    threading.settrace(tr)
if SCEN == 'setprofile':
    def pr(frame, event, arg): pass
    threading.setprofile(pr)

pyroenv.start(app_name='app')
if SCEN == 'replace_after':
    # control: the same replacement done after configure()
    Orig = threading.Thread
    class LibThread(Orig):
        pass
    threading.Thread = LibThread
    SCEN = 'replace_class'

def w_timer(): burn(0.4)
def w_lib(): burn(0.4)
def w_plain(): burn(0.4)
def w_raise(): burn(0.4); raise RuntimeError('boom')
def w_after_raise(): burn(0.4)
def w_pool1(): burn(0.2)
def w_pool2(): burn(0.2)
def w_atexit(): burn(0.4)
def w_main(): burn(0.4)
def w_patched(): burn(0.4)

if SCEN == 'replace_class':
    t1 = threading.Timer(0.01, w_timer); t1.start()
    t2 = threading.Thread(target=w_lib); t2.start()       # LibThread
    t3 = Orig(target=w_plain); t3.start()                  # code that captured the original class
    for t in (t1, t2, t3): t.join()
elif SCEN in ('settrace', 'setprofile'):
    t = threading.Thread(target=w_plain); t.start(); t.join()
    w_main()
elif SCEN == 'pre_import':
    early.join()
elif SCEN == 'raise':
    threading.excepthook = lambda args: None
    t = threading.Thread(target=w_raise); t.start(); t.join()
    t = threading.Thread(target=w_after_raise); t.start(); t.join()
elif SCEN == 'pool':
    import concurrent.futures as cf
    ex = cf.ThreadPoolExecutor(2)
    list(ex.map(lambda _: w_pool1(), range(4)))
    time.sleep(2.5)
    pyroenv.stop()
    pyroenv.start(app_name='app2')
    list(ex.map(lambda _: w_pool2(), range(4)))
    ex.shutdown()
elif SCEN == 'atexit':
    def at():
        t = threading.Thread(target=w_atexit); t.start(); t.join()
    atexit.register(at)
    w_main()
    sys.exit(0)
elif SCEN == 'finalizer':
    # thread started from a __del__ finalizer run by the cyclic GC
    import gc
    class F:
        def __del__(self):
            t = threading.Thread(target=w_patched); t.start(); self_ts.append(t)
    self_ts = []
    a = F(); a.cycle = a; del a; gc.collect()
    for t in self_ts: t.join()
    w_main()
elif SCEN == 'patch_start':
    # instrumentation-style wrapper of Thread.start/run installed after configure (like sentry/otel)
    orig_start = threading.Thread.start; orig_run = threading.Thread.run
    def start(self, *a, **k): return orig_start(self, *a, **k)
    def run(self, *a, **k): return orig_run(self, *a, **k)
    threading.Thread.start = start; threading.Thread.run = run
    t = threading.Thread(target=w_patched); t.start(); t.join()
if SCEN != 'atexit':
    time.sleep(0.3)
    pyroenv.stop()
