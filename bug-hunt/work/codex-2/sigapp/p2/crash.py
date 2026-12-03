# usage: crash.py MODE PROFILER(signal-ctimer|signal-itimer|none)
import sys, os, faulthandler, time, ctypes, mmap
mode, prof = sys.argv[1], sys.argv[2]
if os.environ.get('FH', '1') == '1':
    faulthandler.enable()
if prof != 'none':
    import pyroscope
    pyroscope.configure(app_name='x', server_address='http://127.0.0.1:1', sample_rate=1000,
        cpu_implementation=pyroscope.ProfilerImplementation.Signal,
        signal_timer={'ctimer': pyroscope.SignalTimer.CTimer, 'itimer': pyroscope.SignalTimer.ITimer}[prof.split('-')[1]])
t = time.time()
while time.time() - t < 0.3:
    pass

def segv():
    ctypes.string_at(0x10, 8)

def bus():
    fn = '/tmp/busfile'
    with open(fn, 'wb') as f:
        f.write(b'x' * 8192)
    f = open(fn, 'r+b')
    m = mmap.mmap(f.fileno(), 8192)
    os.truncate(fn, 0)
    buf = (ctypes.c_char * 8192).from_buffer(m)
    return ctypes.string_at(ctypes.addressof(buf) + 4096, 8)

def rec(n):
    return rec(n + 1) + 1

def overflow():
    sys.setrecursionlimit(10**8)
    rec(0)

def abort():
    os.abort()

{'segv': segv, 'bus': bus, 'overflow': overflow, 'abort': abort}[mode]()
print('NOT CRASHED')
