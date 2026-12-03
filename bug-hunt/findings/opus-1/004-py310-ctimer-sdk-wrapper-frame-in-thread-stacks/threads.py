import os, sys, time, threading
sys.path.insert(0, "/h2")
from common import start, stop, burn_until
start()
def work(d): burn_until(d)
t = threading.Thread(target=work, args=(time.time() + 1.5,)); t.start(); t.join()
stop()
