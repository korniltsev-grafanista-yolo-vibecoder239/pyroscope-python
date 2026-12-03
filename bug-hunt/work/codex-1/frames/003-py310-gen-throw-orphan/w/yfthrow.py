# throw()/close() into generators delegating via yield from (genobject.c relinks frames by hand). Single thread:
# every stack must be rooted at <module>.
import os, sys, time
sys.path.insert(0, '/a/harness')
import pyroenv
DUR = float(os.environ.get('CH_DUR', '15'))
def burn(n):
    s = 0
    for i in range(n):
        s += i
def inner():
    while True:
        try:
            yield
        except ValueError:
            burn(3)
def middle():
    yield from inner()
def outer():
    yield from middle()
def run():
    for _ in range(100):
        g = outer(); next(g)
        for _ in range(5):
            g.throw(ValueError)
        g.close()
pyroenv.start()
end = time.time() + DUR
while time.time() < end:
    run()
pyroenv.stop()
print('done', flush=True)
