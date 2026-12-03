import os, sys, time
sys.path.insert(0, "/h2")
sys.setrecursionlimit(10000)
from common import start, stop, burn_until
DEPTHS = [int(x) for x in os.environ.get("DEPTHS", "50,250,251,252,253,254,255,256,300,2000").split(",")]
PHASE = float(os.environ.get("PHASE", "1.0"))
src = []
for d in DEPTHS:
    src.append(f"""
def leaf_{d}(deadline):
    return burn_until(deadline)
def rec_{d}(k, deadline):
    if k == 0:
        return leaf_{d}(deadline)
    return rec_{d}(k - 1, deadline)
""")
exec(compile("".join(src), "/work/gen.py", "exec"))
start()
for d in DEPTHS:
    t0 = time.process_time()
    globals()[f"rec_{d}"](d, time.time() + PHASE)
    print("phase", d, "cpu", round(time.process_time() - t0, 3), flush=True)
stop()
