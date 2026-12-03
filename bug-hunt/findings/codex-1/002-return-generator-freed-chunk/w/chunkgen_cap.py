# Generator function frames landing at a CPython data-stack chunk base: RETURN_GENERATOR pops (frees) the chunk
# before tstate->(cframe->)current_frame is moved to the caller.
import os, sys, time, pyroscope
def genf(a, b, c, d, e, f, g, h):
    yield a
def at_depth(n):
    if n:
        return at_depth(n - 1)
    for _ in range(200):
        genf(1, 2, 3, 4, 5, 6, 7, 8)
    return 0
sys.path.insert(0, '/a/harness')
import pyroenv
pyroenv.start()
sys.setrecursionlimit(5000)
end = time.time() + float(os.environ.get('DUR', '40'))
n = 0
while time.time() < end:
    for d in range(0, 700):
        at_depth(d)
    n += 1
print('ok loops', n, flush=True)
pyroenv.stop()
