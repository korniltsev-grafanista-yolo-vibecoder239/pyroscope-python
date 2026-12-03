import os, threading, pyroscope
ok = pyroscope.configure(application_name="x", server_address=os.environ.get("SERVER", "http://127.0.0.1:4041"), cpu_implementation=pyroscope.ProfilerImplementation.Signal, signal_timer=pyroscope.SignalTimer.CTimer)
print("configure", ok, "Thread._set_native_id =", threading.Thread._set_native_id.__qualname__, threading.Thread._set_native_id.__module__)
pyroscope.shutdown()
