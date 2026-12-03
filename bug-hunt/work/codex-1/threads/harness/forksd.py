# forksd.py SECS: thread A cycles configure/shutdown (CTimer) while main forks; each child starts+joins a thread.
import os, sys, time, threading, signal, warnings, random
warnings.simplefilter("ignore")
import pyroscope
SECS = float(sys.argv[1]); NOPROF = bool(os.environ.get("NOPROF"))
stop = False
def burn():
    while not stop:
        s = 0
        for i in range(500): s += i
spinners = [threading.Thread(target=burn) for _ in range(int(os.environ.get("NT", "48")))]
[t.start() for t in spinners]
def cycler():
    while not stop:
        if not NOPROF:
            pyroscope.configure(application_name="x", server_address="http://127.0.0.1:1",
                cpu_implementation=pyroscope.ProfilerImplementation.Signal,
                signal_timer=pyroscope.SignalTimer.CTimer, sample_rate=1000)
        time.sleep(random.random() * 0.01)
        if not NOPROF: pyroscope.shutdown()
c = threading.Thread(target=cycler); c.start()
end = time.time() + SECS; forks = hung = 0
while time.time() < end:
    pid = os.fork()
    if pid == 0:
        signal.alarm(10)  # a hung child is killed by SIGALRM -> reported as hang
        t = threading.Thread(target=lambda: None); t.start(); t.join()
        os._exit(0)
    _, st = os.waitpid(pid, 0); forks += 1
    if st != 0:
        hung += 1; print("child status", st, "(SIGALRM=14 means hung >10 s)", flush=True)
        if hung >= 3: break
stop = True; c.join(); [t.join() for t in spinners]
print("forks", forks, "bad children", hung)
sys.exit(1 if hung else 0)
