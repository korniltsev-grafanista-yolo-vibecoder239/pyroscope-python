# gevent-patched app: threading.Thread is a greenlet on the main OS thread. One short-lived "thread"
# finishes between two CPU phases on the main thread.
import boot; boot.need('gevent')
import os
if os.environ.get('PATCH', '1') == '1':
    from gevent import monkey; monkey.patch_all()
import time, threading, pyroenv
def burn(n):
    x = 0
    for i in range(n):
        x += i
    return x
def cpu(sec):
    t0 = time.process_time()
    while time.process_time() - t0 < sec:
        burn(2000)
def phase1(): cpu(2.0)
def phase2(): cpu(3.0)
def phase3(): cpu(2.0)
def short_task(): burn(10)
pyroenv.start()
print('get_ident', threading.get_ident(), 'native', threading.get_native_id(), flush=True)
phase1()
t = threading.Thread(target=short_task); t.start(); t.join()
print('green thread ident', t.ident, 'native_id', t.native_id, flush=True)
phase2()
import gevent
t2 = threading.Thread(target=gevent.sleep, args=(30,)); t2.start()   # long-lived green thread, started not finished
phase3()
pyroenv.stop()
print('done')
