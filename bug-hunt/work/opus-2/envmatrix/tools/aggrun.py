import sys, collections, os; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from pprofdec import load_dir
agg=collections.Counter()
for s in load_dir(os.path.expanduser('~/.cache/opus-2/envmatrix/ingest')):
    if s['labels'].get('run')!=sys.argv[1]: continue
    for p in s['profiles']:
        for smp in p['samples']: agg[tuple((os.path.basename(f),n,l) for f,n,l in smp['stack'])]+=smp['val'][0]//10000000
for st,v in agg.most_common(): print(v, ' ; '.join(f"{n}@{f}:{l}" for f,n,l in st))
