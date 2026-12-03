# Parent profiles with the Signal backend, forks; the child calls configure() itself and burns CPU.
import os, sys, time, threading, warnings, logging
import pyroscope, pyroenv
if os.environ.get('LOG'):
    logging.basicConfig(level=logging.DEBUG)
warnings.simplefilter('ignore')

def burn_until(t_end):
    x = 0
    while time.time() < t_end:
        x += 1
def parent_burn(): burn_until(time.time() + 1.0)
def child_main(): burn_until(time.time() + 1.5)
def child_thread(): burn_until(time.time() + 1.5)

if os.environ.get('PARENT', '1') == '1':
    pyroenv.start(app_name='parent')
parent_burn()
pid = os.fork()
if pid == 0:
    r = pyroenv.start(app_name='child', enable_logging=bool(os.environ.get('LOG')))
    sys.stderr.write('child configure returned %r\n' % (r,))
    t = threading.Thread(target=child_thread); t.start()
    child_main(); t.join()
    pyroenv.stop()
    os._exit(0)
parent_burn()
_, st = os.waitpid(pid, 0)
print('child status', st)
if os.environ.get('PARENT', '1') == '1':
    pyroenv.stop()
