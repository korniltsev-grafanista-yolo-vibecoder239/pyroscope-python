"""3.14 subinterpreters. Phase A (main thread, 1.5 s): main-interp main_hot. Phase B (main thread, 1.5 s):
interp.exec() of source defining sub_hot (file /sub/sub_a.py) in a subinterpreter. Phase C (1.5 s): thread T1
runs sub_hot_thread in a subinterpreter while the main thread runs main_hot2 in the main interpreter.
Each hot function prints CPython's own traceback.extract_stack() view."""
import sys, time, threading, pyroenv
from concurrent import interpreters
clk = time.thread_time

SUB = '''
import time, traceback
clk = time.thread_time
def %(name)s(dur):
    print('CPython view (subinterp):', ' ; '.join('%%s (%%s:%%d)' %% (f.name, f.filename, f.lineno) for f in traceback.extract_stack()), flush=True)
    end = clk() + dur
    while clk() < end: pass
%(name)s(1.5)
'''
def view(tag):
    import traceback
    print('CPython view (%s):' % tag, ' ; '.join('%s (%s:%d)' % (f.name, f.filename, f.lineno) for f in traceback.extract_stack()[:-1]), flush=True)

def main_hot(dur):
    view('main')
    end = clk() + dur
    while clk() < end: pass

def run_sub(interp, name, fname):
    interp.exec(compile(SUB % {'name': name}, fname, 'exec')) if False else interp.exec(SUB % {'name': name})

def main_hot2(dur):
    view('main2')
    end = clk() + dur
    while clk() < end: pass

pyroenv.start()
main_hot(1.5)
ia = interpreters.create()
run_sub(ia, 'sub_hot', '/sub/sub_a.py')
ib = interpreters.create()
t = threading.Thread(target=run_sub, args=(ib, 'sub_hot_thread', '/sub/sub_b.py'), name='T1')
t.start()
main_hot2(1.5)
t.join()
pyroenv.stop()
