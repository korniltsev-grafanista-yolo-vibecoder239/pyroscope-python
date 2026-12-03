import signal, time
n = 0
def h(s, f):
    global n; n += 1
signal.signal(signal.SIGPROF, h)
signal.setitimer(signal.ITIMER_PROF, 0.01, 0.01)
t0 = time.process_time(); end = time.time() + 3
while time.time() < end: pass
cpu = time.process_time() - t0
signal.setitimer(signal.ITIMER_PROF, 0, 0)
print("cpu", round(cpu, 3), "signals", n, "expected", round(cpu / 0.01), "ratio", round(n / (cpu / 0.01), 3))
