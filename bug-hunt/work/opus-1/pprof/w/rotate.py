import os, sys, time, json
sys.path.insert(0, "/h2")
import pyroscope
from common import start, stop, burn_until
NSETS = int(os.environ.get("NSETS", "6")); PH = float(os.environ.get("PH", "1.5")); NF = 5
LN = os.environ.get("LNMODE", "LastInstruction")
sets = []
for k in range(NSETS):
    src = "".join(f"def s{k}_f{i}(d):\n    x = 0\n    while time.time() < d:\n        x += 1\n    return x\n" for i in range(NF))
    src += f"def s{k}_mid(d):\n    for f in FS:\n        f(time.time() + 0.003)\n"
    ns = {"time": time}; exec(compile(src, f"/gen/set{k}.py", "exec"), ns)
    ns["FS"] = [ns[f"s{k}_f{i}"] for i in range(NF)]
    sets.append(ns[f"s{k}_mid"])
start(line_no=getattr(pyroscope.LineNo, LN))
log = []
for k in range(NSETS):
    t0 = time.time(); end = t0 + PH
    while time.time() < end:
        sets[k](0)
    log.append((k, t0, time.time()))
stop()
print(json.dumps(log), flush=True)
