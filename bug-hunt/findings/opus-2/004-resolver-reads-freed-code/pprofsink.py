"""Minimal Pyroscope push sink + pprof decoder (no dependencies).

python pprofsink.py serve PORT OUTDIR   -> saves every push request body as OUTDIR/NNNN.bin
python pprofsink.py decode OUTDIR [label=value ...] -> prints collapsed stacks root->leaf with summed values
Also importable: decode_dir(outdir) -> dict[(labels, stack)] -> value
"""
import gzip, os, sys, threading, collections
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer


def varint(b, i):
    r = s = 0
    while True:
        c = b[i]; i += 1
        r |= (c & 0x7F) << s; s += 7
        if c < 0x80:
            return r, i


def fields(b):
    i, n = 0, len(b)
    while i < n:
        key, i = varint(b, i)
        f, wt = key >> 3, key & 7
        if wt == 0:
            v, i = varint(b, i)
        elif wt == 2:
            l, i = varint(b, i); v = b[i:i + l]; i += l
        elif wt == 1:
            v = int.from_bytes(b[i:i + 8], 'little'); i += 8
        elif wt == 5:
            v = int.from_bytes(b[i:i + 4], 'little'); i += 4
        else:
            raise ValueError('wiretype %d' % wt)
        yield f, wt, v


def packed(wt, v):
    if wt == 0:
        return [v]
    out, i = [], 0
    while i < len(v):
        x, i = varint(v, i); out.append(x)
    return out


def signed(x):
    return x - (1 << 64) if x >= 1 << 63 else x


def decode_pprof(b):
    if b[:2] == b'\x1f\x8b':
        b = gzip.decompress(b)
    strings, samples, locs, funcs = [], [], {}, {}
    period = 0
    for f, wt, v in fields(b):
        if f == 6:
            strings.append(v.decode('utf-8', 'replace'))
        elif f == 2:
            lids, vals, labels = [], [], []
            for f2, wt2, v2 in fields(v):
                if f2 == 1: lids += packed(wt2, v2)
                elif f2 == 2: vals += [signed(x) for x in packed(wt2, v2)]
                elif f2 == 3:
                    d = dict((a, c) for a, _, c in fields(v2)); labels.append((d.get(1, 0), d.get(2, 0), d.get(3, 0)))
            samples.append((lids, vals, labels))
        elif f == 4:
            lid, lines = 0, []
            for f2, wt2, v2 in fields(v):
                if f2 == 1: lid = v2
                elif f2 == 4:
                    d = {a: c for a, _, c in fields(v2)}; lines.append((d.get(1, 0), signed(d.get(2, 0))))
            locs[lid] = lines
        elif f == 5:
            d = {a: c for a, _, c in fields(v)}; funcs[d.get(1, 0)] = (d.get(2, 0), d.get(4, 0))
        elif f == 12:
            period = v
    out = []
    for lids, vals, labels in samples:
        frames = []
        for lid in reversed(lids):  # pprof: leaf first
            for fid, line in reversed(locs.get(lid, [])):
                n, fn = funcs.get(fid, (0, 0))
                frames.append((strings[n], strings[fn], line))
        lab = tuple((strings[k], strings[s] if s else str(num)) for k, s, num in labels)
        out.append((frames, vals[0] if vals else 0, lab))
    return out, period


def decode_push(body):
    body = gzip.decompress(body) if body[:2] == b'\x1f\x8b' else body
    series = []
    for f, wt, v in fields(body):
        if f != 1:
            continue
        labels, raws = {}, []
        for f2, wt2, v2 in fields(v):
            if f2 == 1:
                d = {a: c for a, _, c in fields(v2)}
                labels[d.get(1, b'').decode()] = d.get(2, b'').decode()
            elif f2 == 2:
                for f3, wt3, v3 in fields(v2):
                    if f3 == 1:
                        raws.append(v3)
        series.append((labels, raws))
    return series


def decode_dir(outdir, with_lines=False, name_filter=None):
    """Returns Counter[(profile-name label, thread-insensitive stack string)] -> value, and number of pushes."""
    agg = collections.Counter()
    pushes = 0
    for fn in sorted(os.listdir(outdir)):
        if not fn.endswith('.bin'):
            continue
        pushes += 1
        for labels, raws in decode_push(open(os.path.join(outdir, fn), 'rb').read()):
            name = labels.get('__name__', '?')
            if name_filter and name != name_filter:
                continue
            for raw in raws:
                samples, period = decode_pprof(raw)
                for frames, value, _ in samples:
                    if with_lines:
                        key = ';'.join('%s@%s:%d' % (n, os.path.basename(f), l) for n, f, l in frames)
                    else:
                        key = ';'.join(n for n, f, l in frames)
                    agg[(name, key)] += value
    return agg, pushes


class H(BaseHTTPRequestHandler):
    outdir = None
    lock = threading.Lock()
    n = [0]

    def do_POST(self):
        body = self.rfile.read(int(self.headers.get('Content-Length', 0)))
        with self.lock:
            self.n[0] += 1
            p = os.path.join(self.outdir, '%05d.bin' % self.n[0])
        with open(p, 'wb') as fh:
            fh.write(body)
        self.send_response(200); self.send_header('Content-Length', '0'); self.end_headers()

    def log_message(self, *a):
        pass


def serve(port, outdir):
    os.makedirs(outdir, exist_ok=True)
    H.outdir = outdir
    s = ThreadingHTTPServer(('127.0.0.1', port), H)
    t = threading.Thread(target=s.serve_forever, daemon=True)
    t.start()
    return s


if __name__ == '__main__':
    if sys.argv[1] == 'serve':
        serve(int(sys.argv[2]), sys.argv[3]); threading.Event().wait()
    elif sys.argv[1] == 'decode':
        lines = '--lines' in sys.argv
        agg, pushes = decode_dir(sys.argv[2], with_lines=lines)
        tot = sum(agg.values())
        print('pushes=%d total=%d' % (pushes, tot))
        for (name, k), v in agg.most_common():
            print('%s %12d %5.1f%% %s' % (name.split(':')[0], v, 100.0 * v / max(tot, 1), k))
