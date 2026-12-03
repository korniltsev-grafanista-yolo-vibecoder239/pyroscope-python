# Thread churn (short CPU-burning threads), main thread loops over ctypes libc nanosleep and counts EINTR.
import sys, time, ctypes, threading, collections
prof = sys.argv[1]
if prof != 'none':
    import pyroscope
    pyroscope.configure(app_name='x', server_address='http://127.0.0.1:1', sample_rate=int(sys.argv[2]) if len(sys.argv) > 2 else 1000,
        cpu_implementation=pyroscope.ProfilerImplementation.Signal,
        signal_timer={'ctimer': pyroscope.SignalTimer.CTimer, 'itimer': pyroscope.SignalTimer.ITimer}[prof.split('-')[1]])
libc = ctypes.CDLL(None, use_errno=True)
class timespec(ctypes.Structure):
    _fields_ = [('s', ctypes.c_long), ('ns', ctypes.c_long)]
stop = False
def short():
    x = 0
    for i in range(20000): x += i
def spawner():
    while not stop:
        ts = [threading.Thread(target=short) for _ in range(4)]
        for t in ts: t.start()
        for t in ts: t.join()
sp = [threading.Thread(target=spawner) for _ in range(2)]
for t in sp: t.start()
st = collections.Counter(); end = time.time() + 4
while time.time() < end:
    ts = timespec(0, 2000000)
    st['nanosleep_EINTR' if libc.nanosleep(ctypes.byref(ts), None) != 0 and ctypes.get_errno() == 4 else 'nanosleep_ok'] += 1
stop = True
for t in sp: t.join()
print(prof, dict(sorted(st.items())))
