"""analyze.py OUTDIR: compare decoded profile weight per worker vs measured thread CPU."""
import sys, os, json, collections
sys.path.insert(0, os.path.expanduser("~/signal-bug-hunt/artifacts/harness-weights"))
import decode
outdir = sys.argv[1]; verbose = "-v" in sys.argv
res = json.load(open(os.path.join(outdir, "result.json")))
ups = decode.load(os.path.join(outdir, "uploads"))
per_worker = collections.Counter(); stacks = collections.Counter(); total = 0; periods = set(); nup = 0
per_upload = []
for fn, labels, p in ups:
    nup += 1; periods.add(p["period"]); ut = 0
    for frames, vals, lab in p["samples"]:
        v = vals[0]; total += v; ut += v
        key = ";".join("%s:%s" % (f[0], os.path.basename(f[1])) for f in frames)
        stacks[key] += v
        w = [f[0] for f in frames if f[0].startswith("w") and "_" in f[0] and f[0] in res]
        per_worker[w[0] if w else ("<dropped>" if frames and frames[0][0].startswith("[dropped") else "<other>")] += v
    per_upload.append((fn, ut, p["duration_nanos"]))
proc = res.pop("_process")
meas_total = sum(r["cpu_ns"] for r in res.values())
print("py=%s timer=%s rate=%s impl=%s spec=%s uploads=%d periods=%s" % (proc["py"].split()[0], proc["timer"], proc["rate"], proc["impl"], ",".join(proc["spec"]), nup, sorted(periods)))
print("process_cpu=%.3fs  sum_thread_cpu=%.3fs  profile_total=%.3fs  ratio(profile/thread_cpu)=%.3f" % (proc["cpu_ns"]/1e9, meas_total/1e9, total/1e9, total/max(meas_total,1)))
print("%-14s %10s %10s %7s" % ("worker", "cpu_s", "profile_s", "ratio"))
for name in sorted(res):
    c = res[name]["cpu_ns"]; pv = per_worker.get(name, 0)
    print("%-14s %10.3f %10.3f %7.3f" % (name, c/1e9, pv/1e9, pv/c if c else float('nan')))
for k in ("<dropped>", "<other>"):
    if per_worker.get(k): print("%-14s %10s %10.3f" % (k, "-", per_worker[k]/1e9))
if verbose:
    for fn, ut, d in per_upload: print("  upload %s total=%.3fs dur=%.3fs" % (fn, ut/1e9, d/1e9))
    for k, v in stacks.most_common(): print("  %10.3f %s" % (v/1e9, k))
