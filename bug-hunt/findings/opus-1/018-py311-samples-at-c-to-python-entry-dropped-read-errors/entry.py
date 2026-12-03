# C -> Python callback loop: every map() step enters a fresh _PyEval_EvalFrameDefault.
# MODE=map (default), MODE=mapsmall (callback with a 30-iteration loop, fewer entries per second), MODE=re (re.sub with a Python repl, hits 3.12) or MODE=pycall (Python -> Python calls only, control).
import os, time, pyroenv
DUR = float(os.environ.get('WL_DUR', '6'))
MODE = os.environ.get('MODE', 'map')

def tiny(x):
    return x

def go_map():
    for _ in map(tiny, range(10000)):
        pass

def small(x):
    s = 0
    for k in range(30): s += k
    return x

def go_mapsmall():
    for _ in map(small, range(10000)):
        pass

def go_pycall():
    for x in range(10000):
        tiny(x)

import re
_rx = re.compile(r'\w+'); _text = 'hello world foo bar ' * 100
def repl(m):
    s = 0
    for k in range(100): s += k
    return 'x'
def go_re():
    _rx.sub(repl, _text)

go = {'map': go_map, 'mapsmall': go_mapsmall, 're': go_re, 'pycall': go_pycall}[MODE]
pyroenv.start()
t = time.process_time() + DUR
while time.process_time() < t:
    go()
pyroenv.stop()
