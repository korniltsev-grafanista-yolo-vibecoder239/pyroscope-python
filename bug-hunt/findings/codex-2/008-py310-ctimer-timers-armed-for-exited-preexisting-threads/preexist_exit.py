# Threads started BEFORE configure() exit during a CTimer session: are their timers deleted?
import os, sys, threading, time, re
import pyroscope
def ntimers():
    return len(re.findall(r'^ID:', open('/proc/self/timers').read(), re.M))
go = threading.Event()
def worker():
    go.wait()
    x = 0
    for i in range(20000): x += i
ts = [threading.Thread(target=worker) for _ in range(50)]
for t in ts: t.start()
pyroscope.configure(app_name='pre', server_address='http://127.0.0.1:9', sample_rate=100, upload_interval=60,
    cpu_implementation=pyroscope.ProfilerImplementation.Signal, signal_timer=pyroscope.SignalTimer.CTimer)
print(sys.version.split()[0], 'live threads', threading.active_count(), 'timers', ntimers(), flush=True)
go.set()
for t in ts: t.join()
time.sleep(0.2)
print('after the 50 pre-existing threads exited: live threads', threading.active_count(), 'timers', ntimers(), flush=True)
pyroscope.shutdown()
print('after shutdown timers', ntimers(), flush=True)
# second session: attach re-arms every tid still in the registry
pyroscope.configure(app_name='pre2', server_address='http://127.0.0.1:9', sample_rate=100, upload_interval=60,
    cpu_implementation=pyroscope.ProfilerImplementation.Signal, signal_timer=pyroscope.SignalTimer.CTimer, enable_logging=True)
print('second session: live threads', threading.active_count(), 'timers', ntimers(), flush=True)
pyroscope.shutdown()
