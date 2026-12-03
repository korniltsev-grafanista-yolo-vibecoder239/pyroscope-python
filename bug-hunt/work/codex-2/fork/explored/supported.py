# Supported path: shutdown() before fork, configure() again in parent and child.
import os, sys, time, threading
import pyroenv

def burn_until(t_end):
    x = 0
    while time.time() < t_end:
        x += 1
    return x

def parent_before(): burn_until(time.time() + float(os.environ.get('D1', '1.0')))
def parent_after(): burn_until(time.time() + float(os.environ.get('D2', '1.5')))
def child_main(): burn_until(time.time() + float(os.environ.get('D2', '1.5')))
def child_thread(): burn_until(time.time() + float(os.environ.get('D2', '1.5')))

pyroenv.start(app_name='parent1')
parent_before()
pyroenv.stop()
pid = os.fork()
if pid == 0:
    pyroenv.start(app_name='child')
    t = threading.Thread(target=child_thread); t.start()
    child_main(); t.join()
    pyroenv.stop()
    os._exit(0)
pyroenv.start(app_name='parent2')
parent_after()
_, st = os.waitpid(pid, 0)
print('child status', st)
pyroenv.stop()
