# Real fault / sent SIGSEGV after configure: must chain to the previous handler (faulthandler or SIG_DFL).
import os, sys, signal, faulthandler, ctypes, threading, time
how, fh, timer = sys.argv[1], sys.argv[2], sys.argv[3]
if fh == "fh": faulthandler.enable()
import pyroscope
pyroscope.configure(application_name="x", server_address="http://127.0.0.1:1",
    cpu_implementation=pyroscope.ProfilerImplementation.Signal,
    signal_timer=getattr(pyroscope.SignalTimer, timer), sample_rate=1000)
def spin():
    t = time.time() + 0.3
    while time.time() < t: pass
spin()
def victim():
    print("before", flush=True)
    if how == "fault": ctypes.string_at(1)
    elif how == "kill": os.kill(os.getpid(), signal.SIGSEGV)
    elif how == "tkill": signal.pthread_kill(threading.get_ident(), signal.SIGBUS)
    time.sleep(1)
    print("SURVIVED", flush=True)
victim()
