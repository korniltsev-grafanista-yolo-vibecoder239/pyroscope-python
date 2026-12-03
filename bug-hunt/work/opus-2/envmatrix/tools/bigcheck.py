# bigcheck.py RESULT_JSON INGEST_DIR: every leaf_i must sit under mid_(i%97) under <module>; count distinct leaves, totals.
import sys, os, json, glob, re, collections; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from pprofdec import decode_push
res = json.load(open(sys.argv[1])); tot = good = bad = 0; leaves = collections.Counter(); ups = 0; sizes = []; other = collections.Counter()
for p in sorted(glob.glob(os.path.join(sys.argv[2], '*.bin'))):
    for s in decode_push(open(p, 'rb').read()):
        if s['labels'].get('run') != res['run']: continue
        ups += 1; sizes.append(os.path.getsize(p))
        for pr in s['profiles']:
            per = pr['period'] or 1
            for sm in pr['samples']:
                v = sm['val'][0] / per; st = sm['stack']; m = re.fullmatch(r'leaf_(\d+)', st[-1][1]) if st else None
                if not m: other[st[-1][1] if st else '?'] += v; continue
                i = int(m.group(1)); tot += v; leaves[i] += v
                if len(st) >= 3 and st[-2][1] == 'mid_%d' % (i % 97) and st[-3][1] == '<module>': good += v
                else: bad += v
exp = res['cpu'] * res['rate']
print(f"{res['run']}: uploads {ups} (gzip sizes {min(sizes) if sizes else 0}-{max(sizes) if sizes else 0} B), cpu {res['cpu']:.2f}s, expected ~{exp:.0f} samples, leaf samples {tot:.0f} ({100*tot/max(exp,1):.1f}%), distinct leaves {len(leaves)}/{res['k']}, wrong parent {bad:.0f}")
for k, v in other.most_common(4): print(f"   other leaf {k}: {v:.0f}")
