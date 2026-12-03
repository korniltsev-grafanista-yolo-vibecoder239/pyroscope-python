# Deep-stack frame churn: RecursionError at a high limit, generators/async generators/coroutines created, thrown into and closed
# at every depth, exception groups, __del__/weakref callbacks during unwinding, ctypes callbacks deep in the stack, gc mid-recursion.
import os, sys, gc, time, weakref, ctypes, threading
sys.path.insert(0, '/a/harness')
import pyroenv
DUR = float(os.environ.get('CH_DUR', '30')); LIMIT = int(os.environ.get('RECLIMIT', '6000'))
EG = sys.version_info >= (3, 11)
def burn(n):
    s = 0
    for i in range(n):
        s += i
def g():
    try:
        while True:
            try:
                yield
            except KeyError:
                burn(2)
    finally:
        burn(1)
async def ag():
    try:
        for i in range(3):
            yield i
    finally:
        burn(1)
async def co_leaf():
    burn(2)
    return 1
async def co():
    return await co_leaf()
class D:
    def __del__(self):
        burn(1)
        raise RuntimeError('ignored in __del__')
def wcb(r):
    burn(1)
class T: pass
CB = ctypes.CFUNCTYPE(ctypes.c_int, ctypes.c_int)
def cbody(x):
    burn(2)
    if x % 7 == 0:
        raise ValueError('ignored in ctypes callback')
    return x
cb = CB(cbody)
libc = ctypes.CDLL(None)
call_cb = ctypes.CFUNCTYPE(ctypes.c_int, CB, ctypes.c_int)(lambda f, x: f(x))
def drive_agen():
    a = ag()
    try:
        a.asend(None).send(None)
    except StopIteration:
        pass
    try:
        a.athrow(KeyError).send(None)
    except (KeyError, StopIteration, StopAsyncIteration):
        pass
    try:
        a.aclose().send(None)
    except (StopIteration, RuntimeError):
        pass
def drive_coro():
    c = co()
    try:
        c.send(None)
    except StopIteration:
        pass
def eg_level(n):
    if not EG:
        return
    try:
        raise ExceptionGroup('eg', [ValueError(n), KeyError(n), ExceptionGroup('inner', [TypeError(n)])])
    except Exception as e:
        e2 = e.split(ValueError)
rec_count = 0
def rec(n):
    global rec_count
    rec_count += 1
    x = g(); next(x); x.throw(KeyError); x.close()
    if n % 5 == 0:
        drive_agen(); drive_coro()
    if n % 50 == 0:
        eg_level(n)
        call_cb(cb, n)
        d = D(); t = T(); t.r = weakref.ref(d, wcb); t.d = d; t.self = t; d = t = None
    if n % 500 == 0:
        gc.collect()
    return rec(n + 1)
def run_once():
    try:
        rec(0)
    except RecursionError:
        pass
def worker(end):
    while time.time() < end:
        run_once()
if __name__ == '__main__':
    sys.setrecursionlimit(LIMIT)
    threading.stack_size(64 << 20)
    pyroenv.start()
    end = time.time() + DUR
    ts = [threading.Thread(target=worker, args=(end,)) for _ in range(int(os.environ.get('CH_THREADS', '1')))]
    for t in ts: t.start()
    worker(end)
    for t in ts: t.join()
    pyroenv.stop()
    print('done recs', rec_count, flush=True)
