"""Capture server for pyroscope uploads.
usage: python3 server.py OUTDIR [PORT]
Every POST body is saved raw as OUTDIR/NNNN.body; each embedded pprof as OUTDIR/NNNN-S-P.pprof
(decompressed) plus OUTDIR/NNNN-S-P.labels.json. Responds 200.
"""
import sys, os, json, threading, itertools
from http.server import ThreadingHTTPServer, BaseHTTPRequestHandler
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import pb

OUT = sys.argv[1]; PORT = int(sys.argv[2]) if len(sys.argv) > 2 else 4040
os.makedirs(OUT, exist_ok=True)
counter = itertools.count(); lock = threading.Lock()

class H(BaseHTTPRequestHandler):
    def do_POST(self):
        n = int(self.headers.get('Content-Length') or 0)
        body = self.rfile.read(n)
        with lock:
            idx = next(counter)
        base = os.path.join(OUT, '%04d' % idx)
        with open(base + '.body', 'wb') as f:
            f.write(body)
        meta = {'path': self.path, 'headers': dict(self.headers)}
        try:
            if self.path.endswith('/push.v1.PusherService/Push'):
                for si, (labels, profiles) in enumerate(pb.parse_push(body)):
                    for pi, prof in enumerate(profiles):
                        with open('%s-%d-%d.pprof' % (base, si, pi), 'wb') as f:
                            f.write(prof)
                        with open('%s-%d-%d.labels.json' % (base, si, pi), 'w') as f:
                            json.dump(labels, f)
            else:  # legacy /ingest: raw (maybe gzipped) pprof body or multipart
                with open(base + '-0-0.pprof', 'wb') as f:
                    f.write(pb.maybe_gunzip(body))
        except Exception as e:
            meta['error'] = repr(e)
        with open(base + '.meta.json', 'w') as f:
            json.dump(meta, f)
        self.send_response(200); self.send_header('Content-Length', '0'); self.end_headers()
    def log_message(self, *a):
        pass

ThreadingHTTPServer(('0.0.0.0', PORT), H).serve_forever()
