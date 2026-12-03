# Main thread burns CPU in blocked_burn() with SIGPROF blocked, then in unblocked_burn() with it unblocked.
import os, signal, time, pyroenv

def spin(sec):
    t = time.thread_time()
    x = 0
    while time.thread_time() - t < sec:
        x += 1
    return x

def blocked_burn():
    return spin(float(os.environ.get('BLK', '1.0')))

def unblocked_burn():
    return spin(float(os.environ.get('UNB', '1.0')))

def after_unblock_marker():
    return spin(0.0)  # nothing

pyroenv.start()
time.sleep(0.2)
signal.pthread_sigmask(signal.SIG_BLOCK, {signal.SIGPROF})
blocked_burn()
signal.pthread_sigmask(signal.SIG_UNBLOCK, {signal.SIGPROF})
unblocked_burn()
time.sleep(0.1)
pyroenv.stop()
