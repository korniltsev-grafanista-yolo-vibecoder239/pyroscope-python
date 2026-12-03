# C -> Python calls enter _PyEval_EvalFrameDefault constantly; SIGPROF landing in its prologue
# (tstate->cframe published before cframe.current_frame is set, CPython 3.11/3.12) makes the
# unwinder follow an uninitialized pointer.
import os, sys, threading, time
secs = float(os.environ.get("SECS", "10"))
if os.environ.get("NOPROF") != "1":
    import pyroscope
    pyroscope.configure(application_name="x", server_address="http://127.0.0.1:1",
        cpu_implementation=pyroscope.ProfilerImplementation.Signal,
        signal_timer=getattr(pyroscope.SignalTimer, os.environ.get("TIMER", "CTimer")),
        sample_rate=int(os.environ.get("RATE", "10000")))
def f(x):
    return x
def g(x):
    return sorted((x, 1, 2), key=f)[0]
def work():
    stop = time.time() + secs
    data = list(range(64))
    while time.time() < stop:
        sorted(data, key=f)        # C -> Python call per element
        list(map(g, data))         # nested C -> Python -> C -> Python
ths = [threading.Thread(target=work) for _ in range(int(os.environ.get("THREADS", "4")))]
for t in ths: t.start()
work()
for t in ths: t.join()
if os.environ.get("NOPROF") != "1":
    pyroscope.shutdown()
print("done")
