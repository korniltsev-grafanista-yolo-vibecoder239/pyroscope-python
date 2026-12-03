# Fork repeatedly while the Signal profiler samples busy threads at a high rate.
import os, sys, time, threading, signal, warnings
import pyroenv
warnings.simplefilter('ignore')
N = int(os.environ.get('NFORK', '200'))
MODE = os.environ.get('CHILD', 'exit')  # exit | work | thread | configure | shutdown
stop = False
def busy_worker():
    x = 0
    while not stop:
        x += 1
def child_work():
    t_end = time.time() + 0.02
    while time.time() < t_end: pass
def child_thread_fn():
    t_end = time.time() + 0.02
    while time.time() < t_end: pass

pyroenv.start(app_name='parent')
ths = [threading.Thread(target=busy_worker, daemon=True) for _ in range(int(os.environ.get('NTH', '8')))]
for t in ths: t.start()
time.sleep(0.2)
hung = bad = 0
t0 = time.time()
for i in range(N):
    pid = os.fork()
    if pid == 0:
        try:
            if MODE in ('work', 'thread', 'configure', 'shutdown'):
                child_work()
            if MODE == 'thread':
                t = threading.Thread(target=child_thread_fn); t.start(); t.join()
            if MODE == 'configure':
                pyroenv.start(app_name='child')
                t = threading.Thread(target=child_thread_fn); t.start(); t.join()
                child_work()
                pyroenv.stop()
            if MODE == 'shutdown':
                pyroenv.stop()
        except BaseException as e:
            sys.stderr.write('child exc %r\n' % (e,)); os._exit(3)
        if os.environ.get('EXIT', 'os') == 'sys':
            sys.exit(0)
        os._exit(0)
    deadline = time.time() + 10
    while True:
        r, st = os.waitpid(pid, os.WNOHANG)
        if r: break
        if time.time() > deadline:
            hung += 1
            sys.stderr.write('child %d hung (iter %d)\n' % (pid, i))
            os.system('cat /proc/%d/wchan; echo; cat /proc/%d/status | grep -E "State|Threads|SigBlk|SigPnd|ShdPnd"' % (pid, pid))
            os.kill(pid, signal.SIGKILL); os.waitpid(pid, 0); break
        time.sleep(0.005)
    if r and st != 0:
        bad += 1
        sys.stderr.write('child %d status %#x sig=%s exit=%s (iter %d)\n' % (pid, st, os.WTERMSIG(st) if os.WIFSIGNALED(st) else None, os.WEXITSTATUS(st) if os.WIFEXITED(st) else None, i))
print('forks=%d hung=%d bad=%d elapsed=%.1f' % (N, hung, bad, time.time() - t0))
time.sleep(1.0)
stop = True
for t in ths: t.join()
pyroenv.stop()
