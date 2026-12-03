# EINTR battery: interleave CPU bursts with blocking calls that SA_RESTART does not restart.
import sys, os, time, ctypes, ctypes.util, select, socket, threading, queue, signal, errno, collections
prof = sys.argv[1]; DUR = float(sys.argv[2]) if len(sys.argv) > 2 else 4
if prof != 'none':
    import pyroscope
    pyroscope.configure(app_name='x', server_address='http://127.0.0.1:1', sample_rate=1000,
        cpu_implementation=pyroscope.ProfilerImplementation.Signal,
        signal_timer={'ctimer': pyroscope.SignalTimer.CTimer, 'itimer': pyroscope.SignalTimer.ITimer}[prof.split('-')[1]])
libc = ctypes.CDLL(None, use_errno=True)
class timespec(ctypes.Structure):
    _fields_ = [('s', ctypes.c_long), ('ns', ctypes.c_long)]
class pollfd(ctypes.Structure):
    _fields_ = [('fd', ctypes.c_int), ('events', ctypes.c_short), ('revents', ctypes.c_short)]
stats = collections.Counter(); lock = threading.Lock()
def note(k):
    with lock: stats[k] += 1
def burn(n=20000):
    x = 0
    for i in range(n): x += i
r, w = os.pipe()
def worker(idx):
    ls = socket.socket(); ls.bind(('127.0.0.1', 0)); ls.listen(); ls.settimeout(0.001)
    a, b = socket.socketpair(); a.settimeout(0.001)
    q = queue.Queue(); lk = threading.Lock(); lk.acquire()
    sem = ctypes.create_string_buffer(64); libc.sem_init(sem, 0, 0)
    end = time.time() + DUR
    while time.time() < end:
        burn()
        ts = timespec(0, 200000)
        if libc.nanosleep(ctypes.byref(ts), None) != 0: note('c_nanosleep_err%d' % ctypes.get_errno())
        else: note('c_nanosleep_ok')
        burn()
        p = pollfd(r, 1, 0)
        if libc.poll(ctypes.byref(p), 1, 1) < 0: note('c_poll_err%d' % ctypes.get_errno())
        else: note('c_poll_ok')
        burn()
        ts2 = timespec(int(time.time()), 0)
        if libc.sem_trywait(sem) == 0: pass
        burn()
        try: select.select([r], [], [], 0.0005); note('py_select_ok')
        except InterruptedError: note('py_select_EINTR')
        burn()
        try: a.recv(10)
        except socket.timeout: note('py_recv_timeout')
        except InterruptedError: note('py_recv_EINTR')
        burn()
        try: ls.accept()
        except socket.timeout: note('py_accept_timeout')
        except InterruptedError: note('py_accept_EINTR')
        burn()
        try: q.get(timeout=0.0005)
        except queue.Empty: note('py_queue_empty')
        burn()
        if lk.acquire(timeout=0.0005): note('py_lock_WRONGLY_ACQUIRED')
        else: note('py_lock_timeout')
        burn()
        t0 = time.monotonic(); time.sleep(0.0005); dt = time.monotonic() - t0
        note('py_sleep_short' if dt < 0.0005 else 'py_sleep_ok')
        burn()
        try:
            res = signal.sigtimedwait({signal.SIGUSR2}, 0.0005)
            note('py_sigtimedwait_%s' % ('none' if res is None else 'got'))
        except InterruptedError: note('py_sigtimedwait_EINTR')
        burn()
        n = libc.read(r, ctypes.create_string_buffer(1), 0)
        if n < 0: note('c_read_err%d' % ctypes.get_errno())
signal.pthread_sigmask(signal.SIG_BLOCK, {signal.SIGUSR2})
ths = [threading.Thread(target=worker, args=(i,)) for i in range(3)]
for t in ths: t.start()
worker(99)
for t in ths: t.join()
print(prof, dict(sorted(stats.items())))
