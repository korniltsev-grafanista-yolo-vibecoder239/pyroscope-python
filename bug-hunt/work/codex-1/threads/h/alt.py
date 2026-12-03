# alt.py SECS [prof]: faulthandler SIGUSR1 dumps (SA_ONSTACK, faulthandler's sigaltstack) while CPU-bound
import faulthandler, os, signal, sys, threading, time
SECS = float(sys.argv[1]); PROF = len(sys.argv) > 2
devnull = open(os.devnull, "w")
faulthandler.enable()
faulthandler.register(signal.SIGUSR1, file=devnull, all_threads=True, chain=False)
if PROF:
    import pyroscope
    pyroscope.configure(application_name="x", server_address="http://127.0.0.1:1",
        cpu_implementation=pyroscope.ProfilerImplementation.Signal,
        signal_timer=getattr(pyroscope.SignalTimer, os.environ.get("TIMER", "CTimer")), sample_rate=int(os.environ.get("RATE", "10000")))
end = time.time() + SECS
def deep(n):
    if n == 0:
        s = 0
        for i in range(2000): s += i
        return s
    return deep(n - 1)
def burner():
    while time.time() < end: deep(100)
ts = [threading.Thread(target=burner) for _ in range(20)]
[t.start() for t in ts]
main = threading.main_thread().ident
def sender():
    while time.time() < end:
        signal.pthread_kill(main, signal.SIGUSR1)
        for t in ts: 
            try: signal.pthread_kill(t.ident, signal.SIGUSR1)
            except Exception: pass
threading.Thread(target=sender).start()
burner()
[t.join() for t in ts]
print("OK")
