# Worker thread blocks all signals (common idiom so that only the main thread gets SIGINT/SIGTERM),
# then burns CPU. Main thread waits in join().
import os, time, signal, threading, pyroenv
DUR = float(os.environ.get('M_DUR', '4'))
def burn(n):
    x = 0
    for i in range(n):
        x += i
    return x
def worker_cpu():
    t0 = time.thread_time()
    while time.thread_time() - t0 < DUR:
        burn(2000)
def worker():
    mask = os.environ.get('MASK', 'all')
    if mask == 'all':
        signal.pthread_sigmask(signal.SIG_BLOCK, signal.valid_signals())
    elif mask == 'prof':  # leaves SIGSEGV/SIGBUS unblocked (kindasafe precondition)
        signal.pthread_sigmask(signal.SIG_BLOCK, {signal.SIGPROF})
    worker_cpu()
def main_wait(t):
    t.join()
pyroenv.start()
t = threading.Thread(target=worker, name='masked-worker')
t.start()
main_wait(t)
pyroenv.stop()
print('done')
