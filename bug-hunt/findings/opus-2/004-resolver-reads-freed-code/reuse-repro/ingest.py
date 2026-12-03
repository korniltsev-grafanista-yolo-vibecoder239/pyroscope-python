#!/usr/bin/env python3
"""Tiny ingest server: saves every request body (gunzipped if needed) + path/query/headers to OUTDIR.
Usage: ingest.py PORT OUTDIR"""
import gzip, json, os, sys, time, threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

port = int(sys.argv[1]); out = sys.argv[2]; os.makedirs(out, exist_ok=True)
lock = threading.Lock(); counter = [0]

class H(BaseHTTPRequestHandler):
    def do_POST(self):
        n = int(self.headers.get("Content-Length", 0))
        body = self.rfile.read(n)
        if self.headers.get("Content-Encoding") == "gzip":
            body = gzip.decompress(body)
        with lock:
            counter[0] += 1; i = counter[0]
        base = os.path.join(out, f"{i:05d}")
        with open(base + ".bin", "wb") as f: f.write(body)
        with open(base + ".json", "w") as f:
            json.dump({"path": self.path, "recv_time": time.time(), "headers": dict(self.headers)}, f)
        self.send_response(200); self.send_header("Content-Length", "0"); self.end_headers()
    def log_message(self, *a): pass

ThreadingHTTPServer(("0.0.0.0", port), H).serve_forever()
