# Supported path: shutdown() before fork, fork from a non-main thread while another parent thread is alive,
# configure() again in the child (fork thread becomes main) and in the parent.
import os, sys, time, threading, warnings
import pyroenv
warnings.simplefilter('ignore')
def burn_cpu(sec):
    # burn this thread's CPU time (not wall) so contention does not change the expected weights
    t_end = time.thread_time() + sec
    while time.thread_time() < t_end: pass
stop = False
def parent_bg():
    while not stop: burn_cpu(0.01)
def child_forker_burn(): burn_cpu(0.6)
def child_thread(): burn_cpu(0.6)
def parent_after(): burn_cpu(0.6)
res = {}
def forker():
    pyroenv.stop()
    pid = os.fork()
    if pid == 0:
        pyroenv.start(app_name='child')
        t = threading.Thread(target=child_thread); t.start()
        child_forker_burn(); t.join()
        pyroenv.stop()
        os._exit(0)
    res['pid'] = pid
pyroenv.start(app_name='parent1')
bg = threading.Thread(target=parent_bg, daemon=True); bg.start()
burn_cpu(0.3)
f = threading.Thread(target=forker); f.start(); f.join()
pyroenv.start(app_name='parent2')
parent_after()
_, st = os.waitpid(res['pid'], 0)
print('child status', st)
stop = True; bg.join()
pyroenv.stop()
