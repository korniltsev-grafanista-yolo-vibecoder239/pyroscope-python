# Recursion through C: repr(node) -> C slot -> Node.__repr__ (Python) -> repr(child) -> ...
# Each level is one Python frame; on 3.12+ each C -> Python entry also pushes one hidden C-stack shim frame.
# Phases: for each DEPTH, burn ~1 s CPU at the leaf. Expected complete stack per phase:
#   <module> ; phase ; Node.__repr__ x DEPTH ; burn      (DEPTH + 3 Python frames)
import os, time, pyroenv
PH = float(os.environ.get('PHASE_S', '1.0'))

def burn(t):
    while time.process_time() < t:
        pass

class Node:
    def __init__(self, child): self.child = child
    def __repr__(self):
        if self.child is None:
            burn(Node.until)
            return 'leaf'
        return 'N(' + repr(self.child) + ')'

def phase(depth):
    n = None
    for _ in range(depth): n = Node(n)
    Node.until = time.process_time() + PH
    repr(n)

pyroenv.start()
for d in [int(x) for x in os.environ.get('DEPTHS', '60 120 124 125 126 127 128 140 200').split()]:
    phase(d)
pyroenv.stop()
