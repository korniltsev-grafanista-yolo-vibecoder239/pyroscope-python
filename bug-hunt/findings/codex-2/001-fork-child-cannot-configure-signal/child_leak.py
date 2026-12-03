# Parent profiles with Signal CTimer and forks. The child never configures pyroscope (or calls shutdown()),
# then starts a thread. Does the child get POSIX CPU timers / SIGPROF from the leaked parent session?
import os, sys, time, threading, warnings, signal
import pyroscope, pyroenv
warnings.simplefilter('ignore')
pyroenv.start(app_name='parent')
time.sleep(0.3)
pid = os.fork()
if pid == 0:
    if os.environ.get('CHILD_SHUTDOWN'):
        pyroscope.shutdown()
    def burn():
        t_end = time.time() + 1.0
        while time.time() < t_end: pass
    t = threading.Thread(target=burn); t.start()
    time.sleep(0.3)
    timers = open('/proc/self/timers').read()
    print('child /proc/self/timers while a child thread runs:\n' + (timers or '  (none)\n'))
    t.join()
    print('child /proc/self/timers after join:\n' + (open('/proc/self/timers').read() or '  (none)\n'))
    sys.stdout.flush()
    os._exit(0)
os.waitpid(pid, 0)
print('parent /proc/self/timers:', len(open('/proc/self/timers').read().split('ID:')) - 1, 'timers')
pyroenv.stop()
