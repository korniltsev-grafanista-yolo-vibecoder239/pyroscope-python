# check_imports.py INGEST_DIR RUN_ID : the frame directly below importlib's _call_with_frames_removed (exec_module ->
# exec(code, module.__dict__)) is always the imported module's <module> frame. Count weight where it is not.
import sys, os, collections; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from pprofdec import load_dir
good = bad = 0; ex = collections.Counter()
for s in load_dir(sys.argv[1]):
    if s['labels'].get('run') != sys.argv[2]: continue
    for p in s['profiles']:
        for smp in p['samples']:
            st = smp['stack']; v = smp['val'][0]
            for i in range(len(st) - 1):
                if st[i][1] == '_call_with_frames_removed' and st[i - 1][1] == 'FrozenImporter.exec_module' if i else False:
                    continue
                if st[i][1] == '_call_with_frames_removed' and i > 0 and st[i - 1][1] in ('_LoaderBasics.exec_module', 'SourceLoader.exec_module', 'exec_module'):
                    nxt = st[i + 1]
                    if nxt[1] == '<module>' and nxt[0].endswith('.py') and nxt[2] > 0: good += v
                    else: bad += v; ex[f"{nxt[1]}@{nxt[0].split('/lib/')[-1]}:{nxt[2]}"] += v
tot = good + bad
print(f"{sys.argv[2]}: module-exec frames {tot/1e6:.0f} ms, <module> as expected {good/1e6:.0f} ms, WRONG {bad/1e6:.0f} ms ({100*bad/max(tot,1):.1f}%)")
for k, v in ex.most_common(8): print(f"   WRONG {v/1e6:5.0f} ms  frame below _call_with_frames_removed = {k}")
