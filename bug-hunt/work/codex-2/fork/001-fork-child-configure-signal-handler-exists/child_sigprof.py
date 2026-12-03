# Parent profiles with Signal CTimer and forks. The child never uses pyroscope; it installs its own Python SIGPROF
# handler (as a child that uses some other SIGPROF-based tool would) and runs one worker thread for 0.5 s of CPU.
import os, sys, time, threading, signal, warnings
warnings.simplefilter('ignore')
import pyroenv
if os.environ.get('PARENT', '1') == '1':
    pyroenv.start(app_name='parent')
time.sleep(0.2)
pid = os.fork()
if pid == 0:
    hits = [0]
    signal.signal(signal.SIGPROF, lambda s, f: hits.__setitem__(0, hits[0] + 1))
    def burn():
        t_end = time.thread_time() + 0.5
        while time.thread_time() < t_end: pass
    t = threading.Thread(target=burn); t.start()
    while t.is_alive(): time.sleep(0.001)  # let the main thread run Python-level signal handlers
    t.join()
    print('child: SIGPROF handler ran %d times (expected 0: the child armed no timer)' % hits[0], flush=True)
    os._exit(0)
os.waitpid(pid, 0)
if os.environ.get('PARENT', '1') == '1':
    pyroenv.stop()
