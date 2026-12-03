# Pure-python decoder for gzip'd push.v1.PushRequest bodies containing pprof profiles.
import gzip, sys, os, glob, json, collections

def varint(b, i):
    r = s = 0
    while True:
        c = b[i]; i += 1
        r |= (c & 0x7f) << s; s += 7
        if c < 0x80: return r, i

def fields(b):
    i = 0; n = len(b)
    while i < n:
        k, i = varint(b, i); f, t = k >> 3, k & 7
        if t == 0: v, i = varint(b, i)
        elif t == 2:
            l, i = varint(b, i); v = b[i:i+l]; i += l
        elif t == 1: v = int.from_bytes(b[i:i+8], 'little'); i += 8
        elif t == 5: v = int.from_bytes(b[i:i+4], 'little'); i += 4
        else: raise ValueError(f"wire type {t}")
        yield f, t, v

def packed(t, v):
    if t == 0: return [v]
    out = []; i = 0
    while i < len(v):
        x, i = varint(v, i); out.append(x)
    return out

def signed(x): return x - (1 << 64) if x >= 1 << 63 else x

def decode_profile(b):
    if b[:2] == b'\x1f\x8b': b = gzip.decompress(b)
    P = dict(sample_type=[], samples=[], loc={}, fn={}, strings=[], mapping=[], period_type=None, period=None,
             time_nanos=None, duration_nanos=None)
    for f, t, v in fields(b):
        if f == 1:
            P['sample_type'].append({ff: vv for ff, _, vv in fields(v)})
        elif f == 2:
            s = dict(loc=[], val=[], labels=[])
            for ff, tt, vv in fields(v):
                if ff == 1: s['loc'] += packed(tt, vv)
                elif ff == 2: s['val'] += [signed(x) for x in packed(tt, vv)]
                elif ff == 3: s['labels'].append({fff: vvv for fff, _, vvv in fields(vv)})
            P['samples'].append(s)
        elif f == 3: P['mapping'].append(v)
        elif f == 4:
            L = dict(id=0, lines=[])
            for ff, tt, vv in fields(v):
                if ff == 1: L['id'] = vv
                elif ff == 4:
                    ln = {fff: vvv for fff, _, vvv in fields(vv)}
                    L['lines'].append((ln.get(1, 0), signed(ln.get(2, 0))))
            P['loc'][L['id']] = L
        elif f == 5:
            F = {ff: vv for ff, _, vv in fields(v)}
            P['fn'][F.get(1, 0)] = F
        elif f == 6: P['strings'].append(v.decode('utf-8', 'replace'))
        elif f == 9: P['time_nanos'] = v
        elif f == 10: P['duration_nanos'] = v
        elif f == 11: P['period_type'] = {ff: vv for ff, _, vv in fields(v)}
        elif f == 12: P['period'] = v
    S = P['strings']
    out = dict(sample_type=[(S[x.get(1, 0)], S[x.get(2, 0)]) for x in P['sample_type']],
               period=P['period'], period_type=P['period_type'] and (S[P['period_type'].get(1, 0)], S[P['period_type'].get(2, 0)]),
               time_nanos=P['time_nanos'], duration_nanos=P['duration_nanos'], samples=[])
    for s in P['samples']:
        frames = []
        for lid in s['loc']:
            L = P['loc'][lid]
            for fid, line in reversed(L['lines']) if L['lines'] else [(0, 0)]:
                F = P['fn'].get(fid, {})
                frames.append((S[F.get(4, 0)], S[F.get(2, 0)], line))
        frames.reverse()  # root -> leaf
        labels = {}
        for lb in s['labels']:
            labels[S[lb.get(1, 0)]] = S[lb[2]] if lb.get(2) else lb.get(3)
        out['samples'].append(dict(stack=frames, val=s['val'], labels=labels))
    return out

def decode_push(body):
    b = gzip.decompress(body) if body[:2] == b'\x1f\x8b' else body
    series = []
    for f, t, v in fields(b):
        if f != 1: continue
        labels = {}; profs = []
        for ff, tt, vv in fields(v):
            if ff == 1:
                d = {x: y for x, _, y in fields(vv)}
                labels[d.get(1, b'').decode()] = d.get(2, b'').decode()
            elif ff == 2:
                for x, _, y in fields(vv):
                    if x == 1: profs.append(decode_profile(y))
        series.append(dict(labels=labels, profiles=profs))
    return series

def load_dir(d):
    res = []
    for p in sorted(glob.glob(os.path.join(d, '*.bin'))):
        for s in decode_push(open(p, 'rb').read()):
            s['file'] = p; res.append(s)
    return res

if __name__ == '__main__':
    for s in load_dir(sys.argv[1]):
        print('==', s['file'], s['labels'])
        for p in s['profiles']:
            print('  sample_type', p['sample_type'], 'period', p['period'], p['period_type'])
            agg = collections.Counter()
            for smp in p['samples']:
                agg[(tuple(sorted(smp['labels'].items())), tuple(smp['stack']))] += smp['val'][0]
            for (lb, st), v in agg.most_common():
                print('   ', v, dict(lb))
                for fr in st: print('       ', fr)
