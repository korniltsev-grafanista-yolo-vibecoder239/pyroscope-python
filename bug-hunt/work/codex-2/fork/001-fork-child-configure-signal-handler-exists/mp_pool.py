# Parent profiles with Signal; ProcessPoolExecutor workers (start method from env) configure pyroscope in the initializer.
import os, sys, time, warnings, multiprocessing as mp, concurrent.futures as cf
warnings.simplefilter('ignore')
import pyroenv, pyroscope
def init():
    pyroenv.start(app_name='worker')
def worker_burn(d):
    t_end = time.time() + d
    while time.time() < t_end: pass
    return os.getpid()
def task(d):
    return worker_burn(d)
def fini():
    pyroscope.shutdown()
def parent_burn(d):
    t_end = time.time() + d
    while time.time() < t_end: pass
if __name__ == '__main__':
    pyroenv.start(app_name='parent')
    parent_burn(0.5)
    ctx = mp.get_context(os.environ.get('MP') or None)  # unset = platform default
    with cf.ProcessPoolExecutor(2, mp_context=ctx, initializer=init) as ex:
        pids = list(ex.map(task, [0.25] * 8))
        sd = [ex.submit(fini) for _ in range(2)]
        time.sleep(0.5)
    print('workers', sorted(set(pids)))
    parent_burn(0.5)
    pyroenv.stop()
