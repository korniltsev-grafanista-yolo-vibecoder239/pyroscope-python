"""CPython 3.14 subinterpreters, all on the main thread:
  phase create_close: loop `it = interpreters.create(); it.close()` in create_close() for ~1.5 s CPU
  phase sub_exec:     interp.exec(src) where src burns 1.5 s CPU in sub_hot() at <script>:4
The thread is always running main-interpreter frames <module> -> create_close / run_sub (in C) plus, in
sub_exec, the subinterpreter's own frames."""
import time, traceback
from concurrent import interpreters
import pyroenv
clk = time.thread_time

def create_close(dur):
    end = clk() + dur
    n = 0
    while clk() < end:
        it = interpreters.create()
        it.close()
        n += 1
    return n

SRC = 'import time\nclk = time.thread_time\ndef sub_hot(dur):\n    end = clk() + dur\n    while clk() < end: pass\nsub_hot(1.5)\n'

def run_sub(it):
    it.exec(SRC)

pyroenv.start()
t = clk(); n = create_close(1.5); print('create_close: %d interpreters, %.2fs cpu' % (n, clk() - t))
it = interpreters.create()
t = clk(); run_sub(it); print('sub_exec: %.2fs cpu' % (clk() - t))
it.close()
pyroenv.stop()
