"""Specialized __init__ call (CALL_ALLOC_AND_ENTER_INIT, CPython 3.13+) shows CPython's internal
init-cleanup shim frame as an extra `__init__ (__init__:0)` frame between the caller and Cls.__init__.
CPython itself (sys._getframe / traceback) does not show that frame."""
import sys, time, traceback, pyroenv
clk = time.thread_time

class Hot:
    def __init__(self, dur):
        end = clk() + dur
        if dur:
            print('CPython view:', ' ; '.join('%s (%s:%d)' % (f.name, f.filename, f.lineno) for f in traceback.extract_stack()))
        while clk() < end: pass

def make(dur):
    return Hot(dur)

for _ in range(10):  # warm up: CALL specializes to CALL_ALLOC_AND_ENTER_INIT on 3.13+
    make(0)
pyroenv.start()
make(3.0)
pyroenv.stop()
