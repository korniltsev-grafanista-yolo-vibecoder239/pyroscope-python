# Memoized recursion: functools.lru_cache's C wrapper re-enters the eval loop at every level.
# Expected complete stack at the leaf: <module> ; run ; f x DEPTH ; burn   (DEPTH + 3 Python frames)
import os, time, functools, pyroenv
PH = float(os.environ.get('PHASE_S', '1.0'))

def burn(t):
    while time.process_time() < t:
        pass

@functools.lru_cache(maxsize=None)
def f(n):
    if n == 0:
        burn(f.until)
        return 0
    return f(n - 1) + 1

def run(depth):
    f.cache_clear()
    f.until = time.process_time() + PH
    f(depth - 1)

pyroenv.start()
for d in (100, 126, 127, 150):
    run(d)
pyroenv.stop()
