"""(e) Synthetic line tables via code.replace(co_linetable=..., co_firstlineno=...). Every code unit of hot()'s body
(everything after the first two units) maps to one target line L; the prefix uses weird jumps (+huge, no-location,
then a big negative delta). Entries for the body cycle through every location-entry form (3.11+: short 0-9,
one-line 10-12, no-columns 13, long 14; 3.10: (bytes, line) pairs incl. zero-length ranges).
Variants: below_first (firstlineno=1000, L=963), huge (L=2_000_000_000 on 3.11+, 100000 on 3.10), noloc
(body has no location -> CPython f_lineno None). Prints CPython's co_lines() view of the loop offsets."""
import sys, time, types, pyroenv
clk = time.thread_time
PY311 = sys.version_info >= (3, 11)

def hot(dur):
    end = clk() + dur
    while clk() < end: pass

def varint(v):
    out = bytearray()
    while v >= 64:
        out.append(64 | (v & 63)); v >>= 6
    out.append(v)
    return bytes(out)

def svarint(v):
    return varint((v << 1) if v >= 0 else ((-v) << 1) | 1)

def table311(units, first, L, noloc):
    t = bytearray()
    t += bytes([0x80 | (14 << 3) | 0]) + svarint(100000) + varint(0) + varint(1) + varint(2)  # unit 0: +100000
    t += bytes([0x80 | (15 << 3) | 0])                                                       # unit 1: no location
    line = first + 100000
    left = units - 2
    forms = ['nocol', 'short', 'oneline', 'long']
    i = 0
    while left > 0:
        n = min(left, 1 + i % 8)
        if noloc:
            t += bytes([0x80 | (15 << 3) | (n - 1)])
        else:
            delta = L - line if i == 0 else 0
            f = 'nocol' if i == 0 else forms[i % 4]
            if f == 'nocol':
                t += bytes([0x80 | (13 << 3) | (n - 1)]) + svarint(delta)
            elif f == 'short':
                t += bytes([0x80 | ((i % 10) << 3) | (n - 1), 0x11])
            elif f == 'oneline':
                t += bytes([0x80 | (10 << 3) | (n - 1), 3, 7])
            else:
                t += bytes([0x80 | (14 << 3) | (n - 1)]) + svarint(0) + varint(0) + varint(5) + varint(9)
            line += delta
        left -= n; i += 1
    return bytes(t)

def table310(nbytes, first, L, noloc):
    t = bytearray([2, 127])            # bytes 0-1: first+127
    line = first + 127
    t += bytes([0, 0x80])              # zero-length range with "no line" delta (-128): ignored
    left = nbytes - 2
    d = 0 if noloc else L - line
    while abs(d) > 127:                # zero-length ranges carrying big deltas
        step = 127 if d > 0 else -127
        t += bytes([0, step & 0xff]); d -= step; line += step
    first_chunk = True
    while left > 0:
        n = min(left, 254)
        if noloc:
            t += bytes([n, 0x80])
        else:
            t += bytes([n, (d if first_chunk else 0) & 0xff])
        first_chunk = False
        left -= n
    return bytes(t)

def make(variant):
    co = hot.__code__
    first = 1000 if variant == 'below_first' else co.co_firstlineno
    L = {'below_first': 963, 'huge': 2_000_000_000 if PY311 else 100000, 'noloc': None}[variant]
    if PY311:
        tab = table311(len(co.co_code) // 2, first, L, variant == 'noloc')
    else:
        tab = table310(len(co.co_code), first, L, variant == 'noloc')
    kw = dict(co_linetable=tab, co_firstlineno=first, co_name='hot_' + variant)
    if PY311: kw['co_qualname'] = 'hot_' + variant
    new = co.replace(**kw)
    lines = sorted({l for s, e, l in new.co_lines() if e > 4}, key=lambda x: (x is None, x if x is not None else 0))
    print('%s: firstlineno=%d L=%s CPython co_lines() lines of ranges covering offsets >= 4: %s' % (variant, first, L, lines))
    return types.FunctionType(new, globals())

fns = {v: make(v) for v in ('below_first', 'huge', 'noloc')}
pyroenv.start()
fns['below_first'](1.0)
fns['huge'](1.0)
fns['noloc'](1.0)
pyroenv.stop()
