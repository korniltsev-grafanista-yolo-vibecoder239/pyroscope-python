#!/usr/bin/env python3
"""Decode push.v1 PushRequest bodies saved by ingest.py and print full stacks.
Usage: decode.py [--json] FILE.bin...   (stdlib only)"""
import sys, json

def varint(b, i):
    r = s = 0
    while True:
        c = b[i]; i += 1; r |= (c & 0x7f) << s; s += 7
        if c < 0x80: return r, i

def fields(b):
    i = 0
    while i < len(b):
        k, i = varint(b, i); fn, wt = k >> 3, k & 7
        if wt == 0: v, i = varint(b, i)
        elif wt == 2:
            l, i = varint(b, i); v = b[i:i+l]; i += l
        elif wt == 1: v = int.from_bytes(b[i:i+8], 'little'); i += 8
        elif wt == 5: v = int.from_bytes(b[i:i+4], 'little'); i += 4
        else: raise ValueError(wt)
        yield fn, wt, v

def packed(wt, v):
    if wt == 0: return [v]
    out = []; i = 0
    while i < len(v):
        x, i = varint(v, i); out.append(x)
    return out

def s64(x): return x - (1 << 64) if x >= 1 << 63 else x

def parse_pprof(b):
    p = {"sample_type": [], "samples": [], "loc": {}, "fn": {}, "st": [], "time": 0, "dur": 0, "period": 0, "period_type": None}
    for fn, wt, v in fields(b):
        if fn == 1: p["sample_type"].append({f: x for f, _, x in fields(v)})
        elif fn == 2:
            locs, vals, labels = [], [], []
            for f, w, x in fields(v):
                if f == 1: locs += packed(w, x)
                elif f == 2: vals += [s64(y) for y in packed(w, x)]
                elif f == 3: labels.append({ff: xx for ff, _, xx in fields(x)})
            p["samples"].append((locs, vals, labels))
        elif fn == 4:
            lid, lines = 0, []
            for f, w, x in fields(v):
                if f == 1: lid = x
                elif f == 4:
                    d = {ff: xx for ff, _, xx in fields(x)}; lines.append((d.get(1, 0), s64(d.get(2, 0))))
            p["loc"][lid] = lines
        elif fn == 5:
            d = {f: x for f, _, x in fields(v)}; p["fn"][d.get(1, 0)] = (d.get(2, 0), d.get(4, 0))
        elif fn == 6: p["st"].append(v.decode('utf-8', 'replace'))
        elif fn == 9: p["time"] = s64(v)
        elif fn == 10: p["dur"] = s64(v)
        elif fn == 11: p["period_type"] = {f: x for f, _, x in fields(v)}
        elif fn == 12: p["period"] = s64(v)
    st = p["st"]
    stacks = []
    for locs, vals, labels in p["samples"]:
        frames = []
        for lid in reversed(locs):  # root first
            for fid, line in p["loc"][lid]:
                name, fname = p["fn"][fid]
                frames.append(f"{st[name]}@{st[fname]}:{line}")
        lab = {st[l.get(1, 0)]: (st[l[2]] if 2 in l else l.get(3)) for l in labels}
        stacks.append((frames, vals, lab))
    types = [(st[t.get(1, 0)], st[t.get(2, 0)]) for t in p["sample_type"]]
    return {"types": types, "period": p["period"], "time": p["time"], "dur": p["dur"], "stacks": stacks}

def parse_push(b):
    series = []
    for fn, wt, v in fields(b):
        if fn != 1: continue
        labels, profs = {}, []
        for f, w, x in fields(v):
            if f == 1:
                d = {ff: xx for ff, _, xx in fields(x)}; labels[d.get(1, b'').decode()] = d.get(2, b'').decode()
            elif f == 2:
                for ff, _, xx in fields(x):
                    if ff == 1: profs.append(parse_pprof(xx) if xx else None)
        series.append((labels, profs))
    return series

if __name__ == "__main__":
    as_json = "--json" in sys.argv
    files = [a for a in sys.argv[1:] if a != "--json"]
    for path in files:
        for labels, profs in parse_push(open(path, "rb").read()):
            for p in profs:
                if as_json:
                    print(json.dumps({"file": path, "labels": labels, "profile": p})); continue
                print(f"== {path} {labels.get('__name__')} labels={labels}")
                if p is None: print("   EMPTY raw_profile"); continue
                tot = sum(v[0] for _, v, _ in p["stacks"])
                print(f"   types={p['types']} period={p['period']} time={p['time']} dur={p['dur']} nsamples={len(p['stacks'])} total={tot}")
                for frames, vals, lab in sorted(p["stacks"], key=lambda s: -s[1][0]):
                    print(f"   {vals} {lab if lab else ''} {';'.join(frames)}")
