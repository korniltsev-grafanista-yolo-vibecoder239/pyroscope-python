# Tiny ingest server: saves every POST body to OUTDIR/NNNN.bin (gzip'd push.v1.PushRequest), responds 200.
import http.server, os, sys, threading, itertools
OUT = sys.argv[2]; PORT = int(sys.argv[1]); os.makedirs(OUT, exist_ok=True)
ctr = itertools.count(); lock = threading.Lock()
class H(http.server.BaseHTTPRequestHandler):
    def do_POST(self):
        n = int(self.headers.get('Content-Length') or 0)
        body = self.rfile.read(n)
        with lock:
            i = next(ctr)
        sub = self.headers.get('X-Run-Id', '')
        with open(os.path.join(OUT, f"{i:05d}.bin"), 'wb') as f:
            f.write(body)
        with open(os.path.join(OUT, f"{i:05d}.meta"), 'w') as f:
            f.write(f"{self.path}\n{dict(self.headers)}\n")
        self.send_response(200); self.send_header('Content-Length', '0'); self.end_headers()
    def log_message(self, *a): pass
http.server.ThreadingHTTPServer(('0.0.0.0', PORT), H).serve_forever()
