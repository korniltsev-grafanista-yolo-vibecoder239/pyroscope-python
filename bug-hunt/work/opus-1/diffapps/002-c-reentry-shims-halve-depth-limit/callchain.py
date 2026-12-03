# Middleware-style chain of callable objects: each layer's __call__ calls self.next(x).
# Expected complete stack at the leaf: <module> ; run ; M.__call__ x DEPTH ; burn
import os, time, pyroenv
PH = float(os.environ.get('PHASE_S', '1.0'))
def burn(t):
    while time.process_time() < t:
        pass
class M:
    def __init__(self, nxt): self.next = nxt
    def __call__(self, x):
        if self.next is None:
            burn(x)
            return 0
        return self.next(x)
def run(depth):
    m = None
    for _ in range(depth): m = M(m)
    m(time.process_time() + PH)
pyroenv.start()
for d in (100, 126, 127, 150):
    run(d)
pyroenv.stop()
