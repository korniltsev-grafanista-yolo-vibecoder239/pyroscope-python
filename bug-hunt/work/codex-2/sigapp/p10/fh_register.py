# faulthandler.register(SIGUSR1, all_threads=True) dumps on its altstack; hammer SIGUSR1 while the profiler samples at 1000 Hz.
import sys, os, signal, faulthandler, threading, time
prof = sys.argv[1]; DUR = float(sys.argv[2]) if len(sys.argv) > 2 else 6
if prof != 'none':
    import pyroscope
    pyroscope.configure(app_name='x', server_address='http://127.0.0.1:1', sample_rate=1000,
        cpu_implementation=pyroscope.ProfilerImplementation.Signal,
        signal_timer={'ctimer': pyroscope.SignalTimer.CTimer, 'itimer': pyroscope.SignalTimer.ITimer}[prof.split('-')[1]])
devnull = open('/dev/null', 'w')
faulthandler.register(signal.SIGUSR1, file=devnull, all_threads=True, chain=False)
stop = False
def deep(n):
    if n: return deep(n - 1)
    x = 0
    while not stop: x += 1
ths = [threading.Thread(target=deep, args=(80,)) for _ in range(8)]
for t in ths: t.start()
def killer():
    me = os.getpid(); main = threading.main_thread().ident
    while not stop:
        signal.pthread_kill(main, signal.SIGUSR1)
        time.sleep(0.0005)
k = threading.Thread(target=killer); k.start()
end = time.time() + DUR
def burn():
    x = 0
    while time.time() < end: x += 1
deep_main = lambda n: deep_main(n - 1) if n else burn()
deep_main(50)
stop = True
for t in ths + [k]: t.join()
print(prof, 'survived')
