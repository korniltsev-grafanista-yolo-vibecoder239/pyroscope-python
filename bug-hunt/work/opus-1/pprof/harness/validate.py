"""usage: validate.py UPLOAD_DIR... -- strict structural pprof checks on every captured upload; exit 1 on any violation."""
import sys, os
sys.path.insert(0, os.path.expanduser("~/signal-bug-hunt/artifacts/harness")); import pb
def check(path):
    b = pb.maybe_gunzip(open(path, "rb").read()); errs = []
    strings, funcs, locs, samples, st, pt = [], [], [], [], [], None
    period = None; extra = {}
    for f, wt, v in pb.fields(b):
        if f == 6: strings.append(v.decode("utf-8"))
        elif f == 5: funcs.append({ff: vv for ff, _, vv in pb.fields(v)})
        elif f == 4:
            d = {"lines": []}
            for f2, wt2, v2 in pb.fields(v):
                if f2 == 4: d["lines"].append({ff: vv for ff, _, vv in pb.fields(v2)})
                else: d[f2] = v2
            locs.append(d)
        elif f == 2:
            s = {"locs": [], "vals": [], "labels": 0}
            for f2, wt2, v2 in pb.fields(v):
                if f2 == 1: s["locs"] += pb.packed(wt2, v2)
                elif f2 == 2: s["vals"] += [pb.s64(x) for x in pb.packed(wt2, v2)]
                elif f2 == 3: s["labels"] += 1
            samples.append(s)
        elif f == 1: st.append({ff: vv for ff, _, vv in pb.fields(v)})
        elif f == 11: pt = {ff: vv for ff, _, vv in pb.fields(v)}
        elif f == 12: period = v
        elif f == 3: errs.append("unexpected mapping")
        else: extra[f] = v
    S = lambda i: strings[i] if 0 <= i < len(strings) else None
    if not strings or strings[0] != "": errs.append("string_table[0] != ''")
    if len(set(strings)) != len(strings): errs.append("duplicate strings in table")
    fids = [x.get(1, 0) for x in funcs]
    if 0 in fids or len(set(fids)) != len(fids): errs.append("function ids zero/duplicate")
    if fids != list(range(1, len(fids) + 1)): errs.append("function ids not dense 1..n")
    fkeys = [(x.get(2, 0), x.get(4, 0)) for x in funcs]
    if len(set(fkeys)) != len(fkeys): errs.append("functions not deduped")
    for x in funcs:
        if S(x.get(2, 0)) is None or S(x.get(4, 0)) is None: errs.append("function string out of range")
    lids = [x.get(1, 0) for x in locs]
    if 0 in lids or len(set(lids)) != len(lids): errs.append("location ids zero/duplicate")
    if lids != list(range(1, len(lids) + 1)): errs.append("location ids not dense")
    lk = []
    for x in locs:
        if len(x["lines"]) != 1: errs.append("location with %d lines" % len(x["lines"])); continue
        ln = x["lines"][0]
        if ln.get(1, 0) not in set(fids): errs.append("dangling function id %s" % ln.get(1))
        if pb.s64(ln.get(2, 0)) < 0: errs.append("negative line")
        lk.append((ln.get(1, 0), ln.get(2, 0)))
    if len(set(lk)) != len(lk): errs.append("locations not deduped")
    used_l = set(); stacks = set()
    for s in samples:
        if len(s["vals"]) != len(st): errs.append("value count != sample_type count")
        if any(v <= 0 for v in s["vals"]): errs.append("non-positive value %s" % s["vals"])
        if period and any(v % period for v in s["vals"]): errs.append("value not multiple of period")
        for l in s["locs"]:
            if l not in set(lids): errs.append("dangling location %d" % l)
        used_l.update(s["locs"])
        t = tuple(s["locs"])
        if t in stacks: errs.append("duplicate sample stack")
        stacks.add(t)
    unused_l = set(lids) - used_l
    if unused_l: errs.append("%d unused locations" % len(unused_l))
    used_f = {x["lines"][0].get(1, 0) for x in locs if x["lines"]}
    if set(fids) - used_f: errs.append("%d unused functions" % len(set(fids) - used_f))
    refd = {0} | {x.get(2, 0) for x in funcs} | {x.get(4, 0) for x in funcs} | {v for d in st for v in d.values()} | set((pt or {}).values())
    unused_s = [s for i, s in enumerate(strings) if i not in refd]
    if [S(st[0].get(1, 0)), S(st[0].get(2, 0))] != ["cpu", "nanoseconds"]: errs.append("sample_type")
    if not samples: errs.append("empty profile uploaded")
    return errs, len(samples), len(funcs), len(locs), len(strings), unused_s
bad = 0
for d in sys.argv[1:]:
    for n in sorted(os.listdir(d)):
        if not n.endswith(".pprof"): continue
        errs, ns, nf, nl, nstr, unused = check(os.path.join(d, n))
        # unused strings are not invalid, only reported
        if errs: bad += 1
        if errs or os.environ.get("V"):
            print(os.path.join(d, n), "samples", ns, "funcs", nf, "locs", nl, "strings", nstr, "unused_strings", len(unused), unused[:5], sorted(set(errs))[:8])
print("validated, files with violations:", bad)
sys.exit(1 if bad else 0)
