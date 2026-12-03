# Thread A blocks SIGPROF and burns CPU; main thread loops over ctypes libc nanosleep/poll and Python sleeps.
import sys, os, time, ctypes, threading, signal, collections
prof = sys.argv[1]; DUR = 3
if prof != 'none':
    import pyroscope
    pyroscope.configure(app_name='x', server_address='http://127.0.0.1:1', sample_rate=100,
        cpu_implementation=pyroscope.ProfilerImplementation.Signal,
        signal_timer={'ctimer': pyroscope.SignalTimer.CTimer, 'itimer': pyroscope.SignalTimer.ITimer}[prof.split('-')[1]])
libc = ctypes.CDLL(None, use_errno=True)
class timespec(ctypes.Structure):
    _fields_ = [('s', ctypes.c_long), ('ns', ctypes.c_long)]
class pollfd(ctypes.Structure):
    _fields_ = [('fd', ctypes.c_int), ('events', ctypes.c_short), ('revents', ctypes.c_short)]
stop = False
def burner():
    signal.pthread_sigmask(signal.SIG_BLOCK, {signal.SIGPROF})
    x = 0
    while not stop: x += 1
t = threading.Thread(target=burner); t.start()
r, w = os.pipe(); st = collections.Counter(); end = time.time() + DUR
while time.time() < end:
    ts = timespec(0, 5000000)
    st['nanosleep_EINTR' if libc.nanosleep(ctypes.byref(ts), None) != 0 and ctypes.get_errno() == 4 else 'nanosleep_ok'] += 1
    p = pollfd(r, 1, 0)
    st['poll_EINTR' if libc.poll(ctypes.byref(p), 1, 5) < 0 and ctypes.get_errno() == 4 else 'poll_ok'] += 1
stop = True; t.join()
print(prof, dict(sorted(st.items())))
