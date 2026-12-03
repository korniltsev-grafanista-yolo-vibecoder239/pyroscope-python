# Main waits in signal.pause() for SIGALRM after 3 s while other threads churn short-lived CPU-burning threads.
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
def short():
    x = 0
    for i in range(20000): x += i
def spawner():
    # Only SIGALRM is blocked here (inherited by the short threads) so the alarm always reaches main; SIGPROF stays unblocked.
    signal.pthread_sigmask(signal.SIG_BLOCK, {signal.SIGALRM})
    while not stop:
        ts = [threading.Thread(target=short) for _ in range(4)]
        for t in ts: t.start()
        for t in ts: t.join()
sp = [threading.Thread(target=spawner) for _ in range(2)]
for t in sp: t.start()
signal.alarm(3); t0 = time.time()
signal.pause()
dt = time.time() - t0
stop = True
for t in sp: t.join()
print(prof, 'signal.pause() returned after %.3f s, SIGALRM received: %s (expected ~3 s, True)' % (dt, bool(got)))
