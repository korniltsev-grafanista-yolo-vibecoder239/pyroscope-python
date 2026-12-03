# Two foreign (_thread) threads in sequence, each calls threading.current_thread() (as logging does) and burns CPU.
# The first gets a _DummyThread -> registered -> CTimer. Does the second (same pthread ident, new tid) get sampled?
import os, time, _thread, threading, pyroenv
def burn(n):
    x = 0
    for i in range(n):
        x += i
    return x
def cpu(sec):
    t0 = time.thread_time()
    while time.thread_time() - t0 < sec:
        burn(2000)
def first_foreign(): cpu(1.0)
def second_foreign(): cpu(2.0)
def run(fn, done, info):
    t = threading.current_thread()
    info.append((fn.__name__, _thread.get_ident(), threading.get_native_id(), t.name, t.native_id))
    fn()
    done.release()
pyroenv.start()
info = []
for fn in (first_foreign, second_foreign):
    l = _thread.allocate_lock(); l.acquire()
    _thread.start_new_thread(run, (fn, l, info))
    l.acquire(); time.sleep(0.2)
pyroenv.stop()
for i in info: print('fn=%s ident=%d real_tid=%d current_thread=%s its_native_id=%s' % i, flush=True)
