# gevent app offloading CPU work to gevent's threadpool (real OS threads), main greenlet waits.
import boot; boot.need('gevent')
from gevent import monkey; monkey.patch_all()
import os, time, gevent, pyroenv
def burn(n):
    x = 0
    for i in range(n):
        x += i
    return x
def pool_cpu(sec):
    t0 = time.thread_time()
    while time.thread_time() - t0 < sec:
        burn(2000)
    return 1
pyroenv.start()
pool = gevent.get_hub().threadpool
pool.apply(pool_cpu, (3.0,))
pyroenv.stop()
print('done')
