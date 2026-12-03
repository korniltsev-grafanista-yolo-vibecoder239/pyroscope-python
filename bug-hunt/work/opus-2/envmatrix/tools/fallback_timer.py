import os, sys
import pyroscope
ok = pyroscope.configure(application_name="x", server_address=os.environ["SERVER"], cpu_implementation=pyroscope.ProfilerImplementation.Signal, signal_timer=pyroscope.SignalTimer.CTimer)
print("CTimer configure", ok, flush=True)
os.environ["TIMER"] = "ITimer"
sys.argv = ["workload.py"]
exec(open("/t/workload.py").read(), {"__name__": "__main__", "__file__": "/t/workload.py"})
