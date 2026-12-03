"""Minimal stdlib protobuf + pprof + pyroscope PushRequest decoder."""
import gzip, zlib

def varint(b, i):
    r = 0; s = 0
    while True:
        c = b[i]; i += 1
        r |= (c & 0x7f) << s; s += 7
        if not c & 0x80:
            return r, i

def fields(b):
    i = 0; n = len(b)
    while i < n:
        k, i = varint(b, i)
        f, wt = k >> 3, k & 7
        if wt == 0:
            v, i = varint(b, i)
        elif wt == 2:
            l, i = varint(b, i); v = b[i:i+l]; i += l
        elif wt == 1:
            v = int.from_bytes(b[i:i+8], 'little'); i += 8
        elif wt == 5:
            v = int.from_bytes(b[i:i+4], 'little'); i += 4
        else:
            raise ValueError('wire type %d' % wt)
        yield f, wt, v

def s64(v):
    return v - (1 << 64) if v >= 1 << 63 else v

def packed(wt, v):
    if wt == 0:
        return [v]
    out = []; i = 0
    while i < len(v):
        x, i = varint(v, i); out.append(x)
    return out

def maybe_gunzip(b):
    if b[:2] == b'\x1f\x8b':
        return gzip.decompress(b)
    return b

def parse_push(body):
    """PushRequest{series=1: RawProfileSeries{labels=1 LabelPair{name=1,value=2}, samples=2 RawSample{raw_profile=1, ID=2}}}"""
    body = maybe_gunzip(body)
    out = []
    for f, wt, v in fields(body):
        if f != 1: continue
        labels = {}; profiles = []
        for f2, wt2, v2 in fields(v):
            if f2 == 1:
                d = {ff: vv for ff, _, vv in fields(v2)}
                labels[d.get(1, b'').decode()] = d.get(2, b'').decode()
            elif f2 == 2:
                for f3, _, v3 in fields(v2):
                    if f3 == 1:
                        profiles.append(maybe_gunzip(v3))
        out.append((labels, profiles))
    return out

def parse_pprof(b):
    b = maybe_gunzip(b)
    strings = []; samples = []; locs = {}; funcs = {}; sample_types = []; p = {}
    for f, wt, v in fields(b):
        if f == 6:
            strings.append(v.decode('utf-8', 'surrogateescape'))
        elif f == 1:
            d = {ff: vv for ff, _, vv in fields(v)}; sample_types.append((d.get(1, 0), d.get(2, 0)))
        elif f == 2:
            s = {'locs': [], 'values': [], 'labels': []}
            for f2, wt2, v2 in fields(v):
                if f2 == 1: s['locs'] += packed(wt2, v2)
                elif f2 == 2: s['values'] += [s64(x) for x in packed(wt2, v2)]
                elif f2 == 3:
                    s['labels'].append({ff: vv for ff, _, vv in fields(v2)})
            samples.append(s)
        elif f == 4:
            loc = {'id': 0, 'lines': [], 'address': 0}
            for f2, wt2, v2 in fields(v):
                if f2 == 1: loc['id'] = v2
                elif f2 == 3: loc['address'] = v2
                elif f2 == 4:
                    d = {ff: vv for ff, _, vv in fields(v2)}
                    loc['lines'].append((d.get(1, 0), s64(d.get(2, 0))))
            locs[loc['id']] = loc
        elif f == 5:
            d = {ff: vv for ff, _, vv in fields(v)}
            funcs[d.get(1, 0)] = d
        elif f in (9, 10, 12, 14):
            p[f] = s64(v)
        elif f == 11:
            d = {ff: vv for ff, _, vv in fields(v)}; p['period_type'] = (d.get(1, 0), d.get(2, 0))
    S = lambda i: strings[i] if 0 <= i < len(strings) else '<bad string %d>' % i
    res = {'sample_types': [(S(a), S(b_)) for a, b_ in sample_types], 'period': p.get(12),
           'time_nanos': p.get(9), 'duration_nanos': p.get(10), 'samples': []}
    for s in samples:
        frames = []  # leaf first
        for lid in s['locs']:
            loc = locs.get(lid)
            if loc is None:
                frames.append(('<missing loc %d>' % lid, '', 0)); continue
            if not loc['lines']:
                frames.append(('<no line 0x%x>' % loc['address'], '', 0))
            for fid, line in loc['lines']:  # first line entry is innermost
                fn = funcs.get(fid, {})
                frames.append((S(fn.get(2, 0)), S(fn.get(4, 0)), line))
        labels = {}
        for l in s['labels']:
            k = S(l.get(1, 0))
            labels[k] = S(l[2]) if 2 in l else s64(l.get(3, 0))
        res['samples'].append({'stack': list(reversed(frames)), 'values': s['values'], 'labels': labels})
    return res
