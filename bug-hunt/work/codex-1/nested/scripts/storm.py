# Signal storms while the signal profiler samples. usage: storm.py MODE TIMER SECONDS
import os, sys, signal, threading, time, faulthandler
mode, timer, secs = sys.argv[1], sys.argv[2], float(sys.argv[3])
prof = os.environ.get("NOPROF") != "1"
if "fh_before" in mode: faulthandler.enable(all_threads=True)
if prof:
    import pyroscope
    pyroscope.configure(application_name="x", server_address="http://127.0.0.1:1",
        cpu_implementation=pyroscope.ProfilerImplementation.Signal,
        signal_timer=getattr(pyroscope.SignalTimer, timer), sample_rate=int(os.environ.get("RATE", "5000")))
if "fh_after" in mode: faulthandler.enable(all_threads=True)
cnt = [0]
def deep(n):
    if n == 0:
        s = 0
        for i in range(300): s += i * i
        return s
    return deep(n - 1) + 1
busy = [False]
def h(sig, frm):
    cnt[0] += 1
    if busy[0]: return
    busy[0] = True
    try: _h()
    finally: busy[0] = False
def _h():
    deep(40)
    if "nest" in mode:
        try:
            raise ValueError("x")
        except ValueError:
            pass
if "alrm" in mode:
    signal.signal(signal.SIGALRM, h); signal.setitimer(signal.ITIMER_REAL, 0.0005, 0.0005)
if "usr1" in mode or "pkill" in mode:
    signal.signal(signal.SIGUSR1, h)
if "fhreg" in mode:
    devnull = open(os.devnull, "w")
    faulthandler.register(signal.SIGUSR2, file=devnull, all_threads=True, chain=False)
if "siginterrupt" in mode:
    signal.siginterrupt(signal.SIGALRM, True)
if "wakeup" in mode:
    r, w = os.pipe(); os.set_blocking(w, False); signal.set_wakeup_fd(w, warn_on_full_buffer=False)
stop = time.time() + secs
def worker():
    while time.time() < stop:
        deep(60)
        if "sleep" in mode: time.sleep(0.0001)
ths = [threading.Thread(target=worker) for _ in range(4)]
for t in ths: t.start()
pid = os.getpid()
if "usr1" in mode or "fhreg" in mode:
    sig = signal.SIGUSR1 if "usr1" in mode else signal.SIGUSR2
    child = os.fork()
    if child == 0:
        try:
            while True: os.kill(pid, sig)
        except Exception: os._exit(0)
if "pkill" in mode:
    def killer():
        while time.time() < stop:
            for t in ths:
                try: signal.pthread_kill(t.ident, signal.SIGUSR1)
                except Exception: pass
            signal.pthread_kill(threading.main_thread().ident, signal.SIGUSR1)
    threading.Thread(target=killer, daemon=True).start()
if "dtl" in mode:
    devnull = open(os.devnull, "w")
    def dtl():
        while time.time() < stop:
            faulthandler.dump_traceback_later(0.0005, repeat=True, file=devnull)
            time.sleep(0.05)
        faulthandler.cancel_dump_traceback_later()
    threading.Thread(target=dtl, daemon=True).start()
while time.time() < stop:
    deep(30)
    if "siginterrupt" in mode or "wakeup" in mode:
        try: time.sleep(0.0002)
        except InterruptedError: pass
for t in ths: t.join()
if "usr1" in mode or "fhreg" in mode:
    signal.signal(signal.SIGUSR1, signal.SIG_IGN)
    os.kill(child, signal.SIGKILL); os.waitpid(child, 0)
signal.setitimer(signal.ITIMER_REAL, 0)
if prof: pyroscope.shutdown()
print("OK", mode, timer, cnt[0])
