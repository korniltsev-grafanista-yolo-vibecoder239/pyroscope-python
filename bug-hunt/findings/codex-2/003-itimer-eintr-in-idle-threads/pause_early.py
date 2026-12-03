# Main thread waits in signal.pause() for SIGALRM (alarm after 2 s); a worker blocks SIGPROF and burns CPU.
import sys, time, threading, signal
prof = sys.argv[1]
if prof != 'none':
    import pyroscope
    pyroscope.configure(app_name='x', server_address='http://127.0.0.1:1', sample_rate=100,
        cpu_implementation=pyroscope.ProfilerImplementation.Signal,
        signal_timer={'ctimer': pyroscope.SignalTimer.CTimer, 'itimer': pyroscope.SignalTimer.ITimer}[prof.split('-')[1]])
got = []
signal.signal(signal.SIGALRM, lambda s, f: got.append(s))
stop = False
def burner():
    signal.pthread_sigmask(signal.SIG_BLOCK, {signal.SIGPROF, signal.SIGALRM})
    while not stop: pass
t = threading.Thread(target=burner); t.start()
signal.alarm(2); t0 = time.time()
signal.pause()
dt = time.time() - t0
stop = True; t.join()
print(prof, 'signal.pause() returned after %.3f s, SIGALRM received: %s (expected ~2 s, True)' % (dt, bool(got)))
