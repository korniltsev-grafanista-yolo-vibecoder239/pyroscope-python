"""(d) Frames held at their first instruction / prologue (call event: RESUME, COPY_FREE_VARS/MAKE_CELL for
closures/cells, generator and coroutine first entry, generator resume) and at return / yield (return event),
by a sys.setprofile callback that burns CPU while the target frame is suspended there. Ground truth = CPython's
frame.f_lineno of every frame at that moment. usage: d.py OUT_JSON"""
import sys, os, json, time, asyncio, pyroenv
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
clk = time.thread_time
PY311 = sys.version_info >= (3, 11)
DUR = 0.4
EXPECT, CPU, DONE = {}, {}, set()
TARGETS = {'plain', 'with_cell', 'closure_inner', 'gen', 'coro', 'returns_value'}

def frames_of(f):
    out = []
    while f is not None:
        co = f.f_code
        out.append([co.co_qualname if PY311 else co.co_name, co.co_filename, f.f_lineno, co.co_firstlineno])
        f = f.f_back
    return out[::-1]

def prof(frame, event, arg):
    name = frame.f_code.co_name
    if name not in TARGETS or event not in ('call', 'return'):
        return
    n = sum(1 for k in DONE if k[:2] == (name, event))
    label = '%s:%s#%d' % (name, event, n)
    if n >= 2 or label in DONE:
        return
    DONE.add((name, event, n))
    me = sys._getframe()
    spin = me.f_lineno + 4
    EXPECT[label] = frames_of(frame) + [[me.f_code.co_qualname if PY311 else me.f_code.co_name, __file__, spin, me.f_code.co_firstlineno]]
    t = clk()
    end = t + DUR
    while clk() < end: pass
    CPU[label] = clk() - t

def plain(x):
    return x + 1

def with_cell(x):
    y = x
    def g():
        return y
    return g

def outer():
    v = 1
    def closure_inner():
        return v
    return closure_inner

def gen():
    yield 1
    yield 2

async def coro():
    return 3

def returns_value():
    a = 1
    return a

def main():
    out = sys.argv[1]
    pyroenv.start()
    sys.setprofile(prof)
    plain(1)
    with_cell(1)
    outer()()
    for _ in gen():
        pass
    asyncio.run(coro())
    returns_value()
    sys.setprofile(None)
    pyroenv.stop()
    json.dump({'expect': EXPECT, 'cpu': CPU}, open(out, 'w'))
    for k, v in EXPECT.items():
        print(k, ' ; '.join('%s:%s' % (a, c) for a, b, c, d in v[-3:]))

main()
