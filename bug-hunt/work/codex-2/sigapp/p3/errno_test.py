import sys, ctypes, time, threading
prof = sys.argv[1]
if prof != 'none':
    import pyroscope
    pyroscope.configure(app_name='x', server_address='http://127.0.0.1:1', sample_rate=1000,
        cpu_implementation=pyroscope.ProfilerImplementation.Signal,
        signal_timer={'ctimer': pyroscope.SignalTimer.CTimer, 'itimer': pyroscope.SignalTimer.ITimer}[prof.split('-')[1]])
results = {}
def work(name, lib):
    zb = ctypes.c_long(0)
    t = time.time()
    bad = lib.errno_probe(ctypes.c_long(200000), ctypes.c_long(20000), ctypes.byref(zb))
    results[name] = (bad, zb.value, round(time.time() - t, 2))
lib_nogil = ctypes.CDLL('/w/errprobe.so'); lib_gil = ctypes.PyDLL('/w/errprobe.so')
for l in (lib_nogil, lib_gil):
    l.errno_probe.restype = ctypes.c_long
ths = [threading.Thread(target=work, args=('nogil%d' % i, lib_nogil)) for i in range(2)]
for t in ths: t.start()
work('main_gil', lib_gil)
for t in ths: t.join()
print(prof, 'errno mismatches (bad_after_fail, bad_after_zero, seconds):', results)
