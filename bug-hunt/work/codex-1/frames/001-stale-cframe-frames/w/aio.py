# asyncio workload: every sampled stack must be rooted at <module> (single thread, asyncio.run in the main thread).
import os, sys, time, asyncio
sys.path.insert(0, '/a/harness')
import pyroenv
DUR = float(os.environ.get('CH_DUR', '15'))
def burn(n):
    s = 0
    for i in range(n):
        s += i
    return s
async def leaf_coro(i):
    burn(20)
    await asyncio.sleep(0)
    burn(20)
    return i
async def mid_coro(i):
    r = 0
    for _ in range(3):
        r += await leaf_coro(i)
    return r
async def agen(n):
    for i in range(n):
        burn(5)
        yield i
async def task(i):
    s = await mid_coro(i)
    async for v in agen(5):
        s += v
    return s
async def main():
    end = time.time() + DUR
    n = 0
    while time.time() < end:
        await asyncio.gather(*(task(i) for i in range(200)))
        n += 1
    return n
pyroenv.start()
print('rounds', asyncio.run(main()), flush=True)
pyroenv.stop()
