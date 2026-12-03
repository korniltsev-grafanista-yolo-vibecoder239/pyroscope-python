# ingest2.py PORT OUTDIR : saves every POST body as NNNNN.bin with NNNNN.meta (arrival time, status sent, delay).
# env: FAIL_FIRST=N (first N requests get FAIL_CODE, default 500), FAIL_CODE, DELAY=seconds before answering,
#      FAIL_EVERY=k (every k-th request fails)
import http.server, os, sys, threading, itertools, time, json
OUT = sys.argv[2]; PORT = int(sys.argv[1]); os.makedirs(OUT, exist_ok=True)
FAIL_FIRST = int(os.environ.get("FAIL_FIRST", "0")); FAIL_CODE = int(os.environ.get("FAIL_CODE", "500"))
DELAY = float(os.environ.get("DELAY", "0")); FAIL_EVERY = int(os.environ.get("FAIL_EVERY", "0"))
ctr = itertools.count(); lock = threading.Lock()
class H(http.server.BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"
    def do_POST(self):
        t = time.time()
        n = int(self.headers.get('Content-Length') or 0); body = self.rfile.read(n)
        with lock: i = next(ctr)
        code = FAIL_CODE if (i < FAIL_FIRST or (FAIL_EVERY and i % FAIL_EVERY == FAIL_EVERY - 1)) else 200
        with open(os.path.join(OUT, f"{i:05d}.bin"), 'wb') as f: f.write(body)
        with open(os.path.join(OUT, f"{i:05d}.meta"), 'w') as f: json.dump(dict(t=t, code=code, delay=DELAY), f)
        if DELAY: time.sleep(DELAY)
        msg = b"" if code == 200 else b"fail"
        self.send_response(code); self.send_header('Content-Length', str(len(msg))); self.end_headers(); self.wfile.write(msg)
    def log_message(self, *a): pass
http.server.ThreadingHTTPServer(('0.0.0.0', PORT), H).serve_forever()
