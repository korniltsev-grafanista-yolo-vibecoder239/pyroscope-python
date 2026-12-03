# ASAN: parent samples with Signal at 1000 Hz and forks; each child starts daemon threads (sampled by the
# leaked parent CTimer session) and exits through full interpreter finalization while they still run.
import os, sys, time, threading, warnings
warnings.simplefilter('ignore')
import pyroscope
if os.environ.get('NOPYRO') != '1': pyroscope.configure(app_name='p', server_address='http://127.0.0.1:9', sample_rate=1000,
                    cpu_implementation=pyroscope.ProfilerImplementation.Signal,
                    signal_timer=getattr(pyroscope.SignalTimer, os.environ.get('TIMER', 'CTimer')))
def rec(n):
    if n == 0:
        return sum(range(500))
    return rec(n - 1)
def busy():
    while True: rec(30)
for t in [threading.Thread(target=busy, daemon=True) for _ in range(2)]: t.start()
bad = 0; N = int(os.environ.get('NFORK', '40'))
for i in range(N):
    pid = os.fork()
    if pid == 0:
        for t in [threading.Thread(target=busy, daemon=True) for _ in range(4)]: t.start()
        time.sleep(0.05 + (i % 5) * 0.02)
        sys.exit(0)
    _, st = os.waitpid(pid, 0)
    if st: bad += 1; print('child', i, 'status', hex(st), flush=True)
print('forks', N, 'bad', bad, flush=True)
os._exit(0)
