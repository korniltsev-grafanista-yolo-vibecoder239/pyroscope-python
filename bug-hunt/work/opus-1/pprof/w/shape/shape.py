import os, sys, time
sys.path.insert(0, "/h2"); sys.path.insert(0, "/work/dir")
from common import start, stop, burn_until
import a, b
P = float(os.environ.get("PHASE", "1.0"))
def two_lines(deadline):
    while time.time() < deadline:
        burn_until(time.time() + 0.002)
        burn_until(time.time() + 0.002)
class A:
    def run(self, d): return burn_until(d)
class B:
    def run(self, d): return burn_until(d)
def outer(d):
    def inner(d): return burn_until(d)
    return inner(d)
def функция(d): return burn_until(d)
def f(k, d):
    return g(k - 1, d) if k else burn_until(d)
def g(k, d):
    return f(k - 1, d) if k else burn_until(d)
import pyroscope
LN = os.environ.get("LNMODE")
start(application_name=os.environ.get("APP", "hunt"), **({"line_no": getattr(pyroscope.LineNo, LN)} if LN else {}))
for name, fn in [("a", a.work), ("b", b.work), ("two", two_lines), ("A", A().run), ("B", B().run),
                 ("outer", outer), ("uni", функция), ("fg", lambda d: f(9, d))]:
    t0 = time.process_time(); fn(time.time() + P)
    print("phase", name, round(time.process_time() - t0, 3), flush=True)
stop()
