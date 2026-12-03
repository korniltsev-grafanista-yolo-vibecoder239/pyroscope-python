import sys, threading, time, pyroenv
pyroenv.start()
def f(x):
    return x
def g(x):
    return sorted((x, 1, 2), key=f)[0]
def work(secs):
    stop = time.time() + secs
    data = list(range(64))
    while time.time() < stop:
        sorted(data, key=f)
        list(map(g, data))
ths = [threading.Thread(target=work, args=(8,)) for _ in range(4)]
for t in ths: t.start()
work(8)
for t in ths: t.join()
pyroenv.stop()
