import os, sys, time
sys.path.insert(0, "/h2")
from common import start, stop, burn_until
start(mem_enabled=True, tags={"env": "hunt", "team": "x"})
keep = []
def alloc(d):
    while time.time() < d:
        keep.append(bytearray(100000)); burn_until(time.time() + 0.001)
alloc(time.time() + 2.5)
stop()
