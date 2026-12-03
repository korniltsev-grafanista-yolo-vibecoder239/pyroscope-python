# Many short-lived subinterpreters, each running uniquely named CPU-bound functions, then closed.
import os, sys, time
import pyroscope
IMPL = os.environ.get("IMPL", "Signal"); TIMER = os.environ.get("TIMER", "CTimer"); RUN = os.environ.get("RUN_ID", "churn")
N = int(os.environ.get("N", "60")); RATE = int(os.environ.get("RATE", "1000"))
kw = dict(application_name="envmatrix", server_address="http://127.0.0.1:4041", sample_rate=RATE, upload_interval=1, tags={"run": RUN})
if IMPL != "default":
    kw["cpu_implementation"] = getattr(pyroscope.ProfilerImplementation, IMPL)
    kw["signal_timer"] = getattr(pyroscope.SignalTimer, TIMER)
print("configure", pyroscope.configure(**kw), flush=True)
TEMPLATE = '''
import time; SPIN = {spin}
def churn_spin_{i}(deadline):
    x = 0
    while time.monotonic() < deadline:
        x += 1
def churn_outer_{i}(deadline):
    churn_spin_{i}(deadline)
churn_outer_{i}(time.monotonic() + SPIN)
'''
if os.environ.get('MODE') == 'exec':
    def run(code):
        exec(compile(code, '<script>', 'exec'), {'__name__': 'churn'})
elif sys.version_info >= (3, 14):
    from concurrent import interpreters
    def run(code):
        it = interpreters.create(); it.exec(code); it.close()
else:
    try:
        import _interpreters
    except ImportError:
        import _xxsubinterpreters as _interpreters
    def run(code):
        it = _interpreters.create(); _interpreters.exec(it, code); _interpreters.destroy(it)
for i in range(N):
    run(TEMPLATE.format(i=i, spin=float(os.environ.get('SPIN', '0.05'))))
print("shutdown", pyroscope.shutdown(), flush=True)
