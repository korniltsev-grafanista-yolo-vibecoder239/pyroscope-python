"""(2) CPU-heavy Python signal handler (SIGALRM via setitimer REAL, handler burns 1.5 s) interrupting hot_main.
(3) __qualname__ reassignment, functools.update_wrapper, code.replace(co_name/co_qualname/co_filename)
swapped into a warmed-up (specialized) call site. Each hot function prints CPython's own view."""
import sys, time, signal, functools, traceback, types, pyroenv
clk = time.thread_time
def view(tag):
    print('CPython view %s:' % tag, ' ; '.join('%s (%s:%d)' % (f.name, f.filename, f.lineno) for f in traceback.extract_stack()[:-1]), flush=True)

def handler(signum, frame):
    view('handler')
    end = clk() + 1.5
    while clk() < end: pass

def interrupted():
    end = clk() + 3.0
    signal.setitimer(signal.ITIMER_REAL, 0.5)
    while clk() < end: pass

def renamed(d):
    if d: view('renamed')
    end = clk() + d
    while clk() < end: pass
renamed.__qualname__ = 'NotTheRealQualname'
renamed.__name__ = 'not_the_real_name'

def inner(d):
    if d: view('inner')
    end = clk() + d
    while clk() < end: pass
def outer_wrapper(*a):
    return inner(*a)
functools.update_wrapper(outer_wrapper, renamed)

def target(d):
    if d: view('target')
    end = clk() + d
    while clk() < end: pass
def call_target(d):
    return target(d)

signal.signal(signal.SIGALRM, handler)
pyroenv.start()
interrupted()
renamed(1.0)
outer_wrapper(1.0)
for _ in range(20): call_target(0)          # warm up / specialize the call site
target.__code__ = target.__code__.replace(co_name='swapped_name', co_qualname='swapped.qual', co_filename='/swapped/file.py')
call_target(1.0)
pyroenv.stop()
