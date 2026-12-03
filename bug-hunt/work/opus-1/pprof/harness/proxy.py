"""usage: proxy.py OUTDIR PORT UPSTREAM_URL -- saves every upload like artifacts/harness/server.py and forwards it."""
import sys, os, json, threading, itertools, urllib.request
from http.server import ThreadingHTTPServer, BaseHTTPRequestHandler
sys.path.insert(0, "/h"); import pb
OUT, PORT, UP = sys.argv[1], int(sys.argv[2]), sys.argv[3]
os.makedirs(OUT, exist_ok=True); counter = itertools.count(); lock = threading.Lock()
class H(BaseHTTPRequestHandler):
    def do_POST(self):
        body = self.rfile.read(int(self.headers.get('Content-Length') or 0))
        with lock: idx = next(counter)
        base = os.path.join(OUT, '%04d' % idx)
        for si, (labels, profiles) in enumerate(pb.parse_push(body)):
            for pi, prof in enumerate(profiles):
                open('%s-%d-%d.pprof' % (base, si, pi), 'wb').write(prof)
                json.dump(labels, open('%s-%d-%d.labels.json' % (base, si, pi), 'w'))
        hdr = {k: v for k, v in self.headers.items() if k.lower() in ('content-type', 'content-encoding', 'user-agent')}
        req = urllib.request.Request(UP + self.path, data=body, headers=hdr, method='POST')
        try:
            r = urllib.request.urlopen(req, timeout=10); code, rb = r.status, r.read()
        except urllib.error.HTTPError as e:
            code, rb = e.code, e.read()
        json.dump({'path': self.path, 'status': code, 'resp': rb.decode('utf-8', 'replace')[:2000]}, open(base + '.meta.json', 'w'))
        self.send_response(code); self.send_header('Content-Length', str(len(rb))); self.end_headers(); self.wfile.write(rb)
    def log_message(self, *a): pass
ThreadingHTTPServer(('0.0.0.0', PORT), H).serve_forever()
