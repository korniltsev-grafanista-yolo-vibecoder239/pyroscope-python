# Frame-churn workload with a strict call grammar. Every Python frame in this file has a fixed set of
# allowed callers (see validate.py); any other parent/child pair in a sampled stack is a garbage stack.
import os, sys, gc, time, functools, ctypes, threading, weakref
sys.path.insert(0, '/a/harness')
import pyroenv

DUR = float(os.environ.get('CH_DUR', '15'))
THREADS = int(os.environ.get('CH_THREADS', '2'))
PHASES = os.environ.get('CH_PHASES', 'all')

def leaf(n):
    s = 0
    for i in range(n):
        s += i
    return s

def k_sorted(x):
    leaf(3)
    return -x

def phase_sorted():
    sorted(range(200), key=k_sorted)

def k_map(x):
    return leaf(2)

def phase_map():
    list(map(k_map, range(200)))

def k_reduce(a, b):
    leaf(1)
    return a + b

def phase_reduce():
    functools.reduce(k_reduce, range(200))

def gen_inner(n):
    for i in range(n):
        leaf(2)
        yield i

def gen_outer(n):
    yield from gen_inner(n)

def phase_gen():
    for _ in range(20):
        for _ in gen_outer(10):
            pass

def gen_t():
    try:
        while True:
            try:
                v = yield
                leaf(v or 1)
            except ValueError:
                leaf(2)
    finally:
        leaf(3)

def phase_genthrow():
    for _ in range(50):
        g = gen_t()
        next(g)
        g.send(3)
        g.throw(ValueError)
        g.send(2)
        g.close()

def boom():
    raise KeyError(1)

def rec_exc(n):
    try:
        if n == 0:
            boom()
        rec_exc(n - 1)
    finally:
        cleanup()

def cleanup():
    leaf(1)

def phase_exc():
    for _ in range(5):
        try:
            rec_exc(60)
        except KeyError:
            pass

def rec_inf(n):
    return rec_inf(n + 1)

def phase_recerr():
    old = sys.getrecursionlimit()
    sys.setrecursionlimit(200)
    try:
        for _ in range(3):
            try:
                rec_inf(0)
            except RecursionError:
                pass
    finally:
        sys.setrecursionlimit(old)

class D:
    __slots__ = ('x',)
    def __del__(self):
        leaf(1)

def phase_del():
    for _ in range(300):
        d = D()
        d = None

class K:
    __slots__ = ('v',)
    def __hash__(self):
        leaf(1)
        return hash(self.v)
    def __eq__(self, o):
        leaf(1)
        return self.v == o.v

def phase_hash():
    d = {}
    for i in range(100):
        k = K(); k.v = i % 7
        d[k] = i
        d.get(k)

def c_rec(n):
    if n > 0:
        list(map(c_rec, [n - 1]))
    else:
        leaf(5)
    return n

def phase_crec():
    for _ in range(10):
        c_rec(40)

CMP = ctypes.CFUNCTYPE(ctypes.c_int, ctypes.POINTER(ctypes.c_int), ctypes.POINTER(ctypes.c_int))
def qcmp(a, b):
    return a[0] - b[0]
qcmp_c = CMP(qcmp)
libc = ctypes.CDLL(None)
def phase_qsort():
    arr = (ctypes.c_int * 12)(*range(12, 0, -1))
    libc.qsort(arr, 12, ctypes.sizeof(ctypes.c_int), qcmp_c)

class Cyc:
    def __del__(self):
        leaf(1)

def gfin():
    try:
        yield 1
    finally:
        leaf(2)

def wr_cb(r):
    leaf(1)

def gc_cb(phase, info):
    pass

def phase_gc():
    keep = []
    for _ in range(50):
        a = Cyc(); b = Cyc(); a.o = b; b.o = a
        g = gfin(); next(g); a.g = g
        keep.append(weakref.ref(b, wr_cb))
    a = b = g = None
    gc.collect()

def mat_inner():
    f = sys._getframe()
    loc = f.f_locals
    try:
        raise ValueError
    except ValueError as e:
        tb = e.__traceback__
    leaf(1)
    return tb, f

def phase_frames():
    kept = []
    for _ in range(50):
        kept.append(mat_inner())
    kept.clear()

EG_SRC = """
def phase_eg():
    for _ in range(20):
        try:
            raise ExceptionGroup('x', [ValueError(1), KeyError(2)])
        except* ValueError:
            leaf(1)
        except* KeyError:
            leaf(1)
"""
if sys.version_info >= (3, 11):
    exec(compile(EG_SRC, __file__, 'exec'))  # compiled once; code object lives forever
else:
    def phase_eg():
        return

ALL = [phase_sorted, phase_map, phase_reduce, phase_gen, phase_genthrow, phase_exc, phase_recerr,
       phase_del, phase_hash, phase_crec, phase_qsort, phase_gc, phase_frames, phase_eg]
if PHASES != 'all':
    ALL = [f for f in ALL if f.__name__ in PHASES.split(',')]

def main(deadline):
    n = 0
    while time.time() < deadline:
        for p in ALL:
            p()
        n += 1
    return n

def worker(deadline):
    main(deadline)

if __name__ == '__main__':
    gc.callbacks.append(gc_cb)
    if os.environ.get('PYRO_IMPL', 'signal') != 'none':
        pyroenv.start()
    deadline = time.time() + DUR
    ts = [threading.Thread(target=worker, args=(deadline,)) for _ in range(THREADS)]
    for t in ts: t.start()
    print('loops', main(deadline), flush=True)
    for t in ts: t.join()
    if os.environ.get('PYRO_IMPL', 'signal') != 'none':
        pyroenv.stop()
    print('done', flush=True)
