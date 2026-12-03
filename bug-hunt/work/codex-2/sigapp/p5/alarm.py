# App uses setitimer(ITIMER_REAL or ITIMER_VIRTUAL) with a Python handler that burns CPU.
import os, signal, time, pyroenv
WHICH = os.environ.get('GT_TRACE') or 'real'
def spin_until(t_end):
    x = 0
    while time.thread_time() < t_end:
        x += 1
def handler(signum, frame):
    spin_until(time.thread_time() + 0.002)
def main_work(sec):
    spin_until(time.thread_time() + sec)
pyroenv.start()
time.sleep(0.2)
sig, it = (signal.SIGALRM, signal.ITIMER_REAL) if WHICH == 'real' else (signal.SIGVTALRM, signal.ITIMER_VIRTUAL)
signal.signal(sig, handler)
signal.setitimer(it, 0.004, 0.004)
t0 = time.thread_time()
main_work(3.0)
signal.setitimer(it, 0)
print('cpu', round(time.thread_time() - t0, 3))
time.sleep(0.1)
pyroenv.stop()
