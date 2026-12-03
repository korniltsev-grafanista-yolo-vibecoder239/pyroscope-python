import os, sys, time
sys.path.insert(0, "/h2")
from common import start, stop, burn_until
N = int(os.environ.get("NFUNC", "50000")); NL = int(os.environ.get("NAMELEN", "100"))
src = "".join(f"def f_{i}_{'x' * NL}(d):\n    return burn_until(d)\n" for i in range(N))
ns = {"burn_until": burn_until}; exec(compile(src, "/gen/big.py", "exec"), ns)
fns = [v for k, v in ns.items() if k.startswith("f_")]
start(application_name="big")
t0 = time.process_time(); end = time.time() + float(os.environ.get("DUR", "12")); i = 0
while time.time() < end:
    fns[i % N](time.time() + 0.0004); i += 1
print("calls", i, "cpu", round(time.process_time() - t0, 2), flush=True)
stop()
