# asyncio task cancellation (CancelledError thrown into an await chain) with cleanup work in finally blocks.
# Single thread: every stack must be rooted at <module>.
import os, sys, time, asyncio
sys.path.insert(0, '/a/harness')
import pyroenv
DUR = float(os.environ.get('CH_DUR', '15'))
def burn(n):
    s = 0
    for i in range(n):
        s += i
async def leaf():
    try:
        await asyncio.sleep(3600)
    finally:
        burn(300)          # cleanup work running inside the cancellation throw()
async def mid():
    try:
        await leaf()
    finally:
        burn(100)
async def handler():
    await mid()
async def main():
    end = time.time() + DUR
    n = 0
    while time.time() < end:
        tasks = [asyncio.ensure_future(handler()) for _ in range(200)]
        await asyncio.sleep(0)
        for t in tasks:
            t.cancel()
        await asyncio.gather(*tasks, return_exceptions=True)
        n += 1
    return n
pyroenv.start()
print('rounds', asyncio.run(main()), flush=True)
pyroenv.stop()
