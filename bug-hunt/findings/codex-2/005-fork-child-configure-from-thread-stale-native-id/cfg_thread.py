# Fork child (parent never runs pyroscope, or shuts it down first) configures pyroscope CTimer from a helper
# thread; the child's main thread then burns CPU.
import os, sys, time, threading, warnings, logging
warnings.simplefilter('ignore')
import pyroscope, pyroenv
def burn_cpu(sec):
    t_end = time.thread_time() + sec
    while time.thread_time() < t_end: pass
def child_main(): burn_cpu(1.0)
def child_helper(): burn_cpu(0.3)
if os.environ.get('PARENT_RUN'):
    pyroenv.start(app_name='parent'); burn_cpu(0.2); pyroenv.stop()
pid = os.fork()
if pid == 0:
    m = threading.main_thread()
    sys.stderr.write('child pid=%d get_native_id(main)=%d main_thread().native_id=%r\n' % (os.getpid(), threading.get_native_id(), m.native_id))
    where = os.environ.get('WHERE', 'thread')
    if where == 'thread':
        t = threading.Thread(target=lambda: pyroenv.start(app_name='child', enable_logging=True)); t.start(); t.join()
    else:
        pyroenv.start(app_name='child', enable_logging=True)
    h = threading.Thread(target=child_helper); h.start()
    child_main(); h.join()
    pyroenv.stop()
    os._exit(0)
os.waitpid(pid, 0)
