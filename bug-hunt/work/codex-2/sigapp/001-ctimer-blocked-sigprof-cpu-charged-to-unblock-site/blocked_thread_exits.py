# A worker thread blocks SIGPROF for its whole life and burns 1 s CPU; the main thread burns 1 s afterwards.
import signal, threading, time, pyroenv
def spin(sec):
    t = time.thread_time()
    while time.thread_time() - t < sec: pass
def worker_burn():
    signal.pthread_sigmask(signal.SIG_BLOCK, {signal.SIGPROF})
    spin(1.0)
def main_burn():
    spin(1.0)
pyroenv.start()
time.sleep(0.2)
t = threading.Thread(target=worker_burn); t.start(); t.join()
main_burn()
time.sleep(0.1)
pyroenv.stop()
