import os, sys, time, asyncio
sys.path.insert(0, "/h2")
from common import start, stop
P = float(os.environ.get("PHASE", "1.0"))
def spin(n=2000):
    x = 0
    for i in range(n):
        x += i
    return x
class Obj:
    def __init__(self):
        spin()
def phase_init(d):
    while time.time() < d:
        Obj()
def keyf(v):
    spin(); return v
def phase_sorted(d):
    while time.time() < d:
        sorted(range(20), key=keyf)
def gen():
    while True:
        spin(); yield 1
def phase_gen(d):
    g = gen()
    while time.time() < d:
        next(g)
async def inner_coro():
    spin()
async def outer_coro(d):
    while time.time() < d:
        await inner_coro()
def phase_async(d):
    asyncio.run(outer_coro(d))
class Prop:
    @property
    def p(self):
        return spin()
def phase_prop(d):
    o = Prop()
    while time.time() < d:
        o.p
def phase_comp(d):
    while time.time() < d:
        [spin() for _ in range(3)]
start(application_name=os.environ.get("APP", "hunt"))
for fn in [phase_init, phase_sorted, phase_gen, phase_async, phase_prop, phase_comp]:
    t0 = time.process_time(); fn(time.time() + P)
    print(fn.__name__, round(time.process_time() - t0, 3), flush=True)
stop()
