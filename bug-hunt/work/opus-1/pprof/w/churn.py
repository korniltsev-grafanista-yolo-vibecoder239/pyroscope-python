import os, sys, time, gc
sys.path.insert(0, "/h2")
from common import start, stop, burn_until
N = int(os.environ.get("NFUNC", "2000")); W = int(os.environ.get("WINDOWS", "40")); NL = int(os.environ.get("NAMELEN", "200"))
def rss():
    return int(open("/proc/self/statm").read().split()[1]) * 4096 // 1024
start() if os.environ.get("IMPL") != "none" else None
for w in range(W):
    src = "".join(f"def f_{w}_{i}_{'x' * NL}(d):\n    return burn_until(d)\n" for i in range(N))
    ns = {"burn_until": burn_until}
    exec(compile(src, f"/gen/window_{w}_{'y' * NL}.py", "exec"), ns)
    fns = [v for k, v in ns.items() if k.startswith("f_")]
    end = time.time() + 1.0
    while time.time() < end:
        for fn in fns:
            fn(time.time() + 0.0005)
    del ns, fns, src; gc.collect()
    print("window", w, "rss_kb", rss(), flush=True)
stop()
print("final rss_kb", rss(), flush=True)
