# No SDK: count ITIMER_PROF (10 ms) SIGPROF deliveries while 4 threads do 50 us bursts + 5 ms sleeps for 6 s.
import signal, time, threading
n = 0
def h(s, f):
    global n; n += 1
signal.signal(signal.SIGPROF, h); signal.setitimer(signal.ITIMER_PROF, 0.01, 0.01)
def run(d):
    while time.time() < d:
        t = time.thread_time() + 50e-6
        while time.thread_time() < t: pass
        time.sleep(0.005)
p0 = time.process_time(); d = time.time() + 6
ts = [threading.Thread(target=run, args=(d,)) for _ in range(4)]; [t.start() for t in ts]; [t.join() for t in ts]
cpu = time.process_time() - p0; signal.setitimer(signal.ITIMER_PROF, 0, 0)
print("process cpu %.3f s, SIGPROF delivered %d, expected ~%d (ratio %.2f)" % (cpu, n, cpu / 0.01, n / (cpu / 0.01)))
