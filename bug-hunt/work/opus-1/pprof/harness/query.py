"""usage: query.py SERVICE [BASE_URL] -- SelectMergeProfile for process_cpu over the last hour; prints RLE stacks like summ.py."""
import sys, os, json, time, urllib.request, collections, base64
svc = sys.argv[1]; base = sys.argv[2] if len(sys.argv) > 2 else "http://127.0.0.1:14040"
now = int(time.time() * 1000)
req = {"profileTypeID": "process_cpu:cpu:nanoseconds:cpu:nanoseconds", "labelSelector": '{service_name="%s"}' % svc,
       "start": now - 3600_000, "end": now + 60_000}
r = urllib.request.urlopen(urllib.request.Request(base + "/querier.v1.QuerierService/SelectMergeProfile",
    data=json.dumps(req).encode(), headers={"Content-Type": "application/json"}))
p = json.loads(r.read())
st = p.get("stringTable", [])
fn = {f["id"]: f for f in p.get("function", [])}
loc = {l["id"]: l for l in p.get("location", [])}
def rle(stack):
    out = []
    for fr in stack:
        if out and out[-1][0] == fr: out[-1][1] += 1
        else: out.append([fr, 1])
    return " ; ".join("%s(%s:%d)%s" % (f[0], os.path.basename(f[1]), f[2], "" if n == 1 else " x%d" % n) for f, n in out)
tot = collections.Counter()
for s in p.get("sample", []):
    frames = []
    for lid in s.get("locationId", []):
        for ln in loc[lid].get("line", []):
            f = fn[ln["functionId"]]
            frames.append((st[int(f.get("name", 0))], st[int(f.get("filename", 0))], int(ln.get("line", 0))))
    tot[rle(list(reversed(frames)))] += int(s["value"][0])
g = sum(tot.values())
for k, v in tot.most_common(int(os.environ.get("TOP", "60"))):
    print("%9.0fms %5.1f%%  %s" % (v / 1e6, 100 * v / max(g, 1), k))
print("server grand total ms", g / 1e6, "distinct stacks", len(tot))
