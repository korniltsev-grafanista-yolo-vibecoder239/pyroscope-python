# Realistic trigger for 002: gevent app uses a ThreadPoolExecutor (workers are green threads after patching).
import boot; boot.need('gevent')
from gevent import monkey; monkey.patch_all()
import time, concurrent.futures, pyroenv
def burn(n):
    x = 0
    for i in range(n):
        x += i
    return x
def cpu(sec):
    t0 = time.process_time()
    while time.process_time() - t0 < sec:
        burn(2000)
def io_task(i):
    time.sleep(0.01)    # patched: cooperative
    return i
def before_pool(): cpu(2.0)
def after_pool(): cpu(3.0)
pyroenv.start()
before_pool()
with concurrent.futures.ThreadPoolExecutor(max_workers=4) as ex:
    print(sum(ex.map(io_task, range(20))), flush=True)
after_pool()
pyroenv.stop()
print('done')
