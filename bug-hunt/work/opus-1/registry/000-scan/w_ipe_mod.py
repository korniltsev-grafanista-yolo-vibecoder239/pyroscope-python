import time
def burn(stop):
    x = 0
    while time.monotonic() < stop:
        for i in range(2000): x += i * i
def w_ipe(dur):
    t0 = time.thread_time(); burn(time.monotonic() + dur); return int((time.thread_time() - t0) * 1e9)
