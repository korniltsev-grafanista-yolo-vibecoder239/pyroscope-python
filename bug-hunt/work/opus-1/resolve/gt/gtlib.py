"""Ground-truth recorder: each hot function calls gt(label) on the line just before its one-line spin loop."""
import sys, time, json, os
PY311 = sys.version_info >= (3, 11)
EXPECT = {}
CPU = {}
DUR = float(os.environ.get('GT_DUR', '0.4'))
clk = time.thread_time
WARMUP = False

def name_of(co):
    return co.co_qualname if PY311 else co.co_name

def frames_of(f, leaf_delta):
    stack = []
    first = True
    while f is not None:
        co = f.f_code
        line = f.f_lineno
        if first and line is not None:
            line += leaf_delta
        stack.append([name_of(co), co.co_filename, line, co.co_firstlineno])
        first = False
        f = f.f_back
    stack.reverse()
    return stack

def gt(label, leaf_delta=1, depth=1, extra=(), dur=None):
    """Record expected stack for label: caller frames at their current line, leaf at f_lineno+leaf_delta,
    plus synthetic extra frames appended (name, file, line, firstlineno). Returns spin deadline."""
    if WARMUP:
        return clk()
    stack = frames_of(sys._getframe(depth), leaf_delta) + [list(e) for e in extra]
    EXPECT.setdefault(label, stack)
    t = clk()
    CPU.setdefault(label, [t, None])
    return t + (DUR if dur is None else dur)

def done(label):
    CPU[label][1] = clk()

def dump(path):
    with open(path, 'w') as f:
        json.dump({'expect': EXPECT, 'cpu': {k: v[1] - v[0] for k, v in CPU.items() if v[1]},
                   'version': list(sys.version_info[:2])}, f)
