"""(a) SIGUSR1 sent from another thread, CPU-heavy handler (1.0 s) interrupting `interrupted2` on the main thread;
    plus nested: SIGALRM handler interrupted by SIGUSR1 handler.
(b) code.replace(co_firstlineno=5000, co_name, co_qualname, co_filename) after warm-up; __code__ swapped while running
    (running frame keeps the old code; next call uses new code)."""
import sys, os, time, signal, threading, traceback, types, pyroenv
clk = time.thread_time
PY311 = sys.version_info >= (3, 11)
def view(tag):
    print('CPython view %s:' % tag, ' ; '.join('%s (%s:%d)' % (f.name, f.filename, f.lineno) for f in traceback.extract_stack()[:-1]), flush=True)

def usr1(signum, frame):
    view('usr1')
    end = clk() + 1.0
    while clk() < end: pass

def alrm(signum, frame):
    view('alrm')
    end = clk() + 2.0
    threading.Timer(0.2, os.kill, (os.getpid(), signal.SIGUSR1)).start()
    while clk() < end: pass

def interrupted2():
    threading.Timer(0.3, os.kill, (os.getpid(), signal.SIGUSR1)).start()
    end = clk() + 2.0
    while clk() < end: pass

def nested():
    signal.setitimer(signal.ITIMER_REAL, 0.3)
    end = clk() + 4.0
    while clk() < end: pass

def target(d):
    if d: view('target')
    end = clk() + d
    while clk() < end: pass
def call_target(d):
    return target(d)

def swapper(d):
    if d: view('swapper-old')
    swapper.__code__ = replacement.__code__   # swap while this frame is running
    end = clk() + d
    while clk() < end: pass
def replacement(d):
    if d: view('swapper-new')
    end = clk() + d
    while clk() < end: pass

signal.signal(signal.SIGUSR1, usr1)
signal.signal(signal.SIGALRM, alrm)
pyroenv.start()
interrupted2()
nested()
for _ in range(20): call_target(0)
kw = dict(co_firstlineno=5000, co_name='fl_name', co_filename='/swapped/fl.py')
if PY311: kw['co_qualname'] = 'fl.qual'
target.__code__ = target.__code__.replace(**kw)
call_target(1.0)
swapper(1.0)     # old code runs (swaps itself)
swapper(1.0)     # new code
pyroenv.stop()
