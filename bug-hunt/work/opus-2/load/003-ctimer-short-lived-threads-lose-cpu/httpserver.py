"""ThreadingHTTPServer (one thread per request); each request burns ~REQ_MS of Python CPU in handle_leaf.
A client in a separate (unprofiled) process sends requests for DUR seconds. Per-request CPU measured with thread_time."""
import json, os, socket, subprocess, sys, threading, time
from http.server import ThreadingHTTPServer, BaseHTTPRequestHandler
import pyroscope
PORT = os.environ["PORT"]; DUR = float(os.environ.get("DUR", "6")); REQ_MS = float(os.environ.get("REQ_MS", "3"))
IMPL = os.environ.get("IMPL", "signal")
total = [0.0, 0]; lock = threading.Lock()
def handle_leaf():
    t0 = time.thread_time(); end = t0 + REQ_MS / 1000
    x = 0
    while time.thread_time() < end:
        for i in range(500): x += i * i
    return time.thread_time() - t0
class H(BaseHTTPRequestHandler):
    def do_GET(self):
        dt = handle_leaf()
        with lock: total[0] += dt; total[1] += 1
        self.send_response(200); self.send_header("Content-Length", "2"); self.end_headers(); self.wfile.write(b"ok")
    def log_message(self, *a): pass
srv = ThreadingHTTPServer(("127.0.0.1", 0), H); sport = srv.server_address[1]
kw = dict(application_name="http", server_address=f"http://127.0.0.1:{PORT}", sample_rate=100, upload_interval=60)
if IMPL == "signal":
    kw["cpu_implementation"] = pyroscope.ProfilerImplementation.Signal; kw["signal_timer"] = pyroscope.SignalTimer.CTimer
assert pyroscope.configure(**kw)
threading.Thread(target=srv.serve_forever, daemon=True).start()
client = f"""
import time, http.client
end = time.monotonic() + {DUR}
while time.monotonic() < end:
    c = http.client.HTTPConnection("127.0.0.1", {sport}); c.request("GET", "/"); c.getresponse().read(); c.close()
"""
procs = [subprocess.Popen([sys.executable, "-c", client]) for _ in range(4)]
for p in procs: p.wait()
srv.shutdown(); pyroscope.shutdown()
out = {"rate": 100, "timer": "ctimer", "impl": IMPL, "workers": "", "main": "none", "main_cpu": 0,
       "per_kind_cpu": {"handle": total[0]}, "per_kind_n": {"requests": total[1]}, "process_cpu": 0, "wall": 0}
json.dump(out, open(os.environ["OUT"], "w")); print(out)
