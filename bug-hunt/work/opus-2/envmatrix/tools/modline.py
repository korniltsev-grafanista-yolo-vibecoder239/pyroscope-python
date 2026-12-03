import sys, os, collections; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from pprofdec import load_dir
c = collections.Counter()
for s in load_dir(os.path.expanduser('~/.cache/opus-2/envmatrix/ingest')):
    if s['labels'].get('run') != sys.argv[1]: continue
    for p in s['profiles']:
        for smp in p['samples']:
            st = smp['stack']
            if st and st[0][0] == '<script>' and st[0][1] == '<module>':
                c[st[0][2]] += smp['val'][0]
tot = sum(c.values())
print(sys.argv[1], {k: v // 1000000 for k, v in c.items()}, "line0 share %.1f%%" % (100 * c[0] / tot if tot else 0))
