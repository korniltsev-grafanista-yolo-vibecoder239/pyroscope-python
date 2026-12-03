import os, sys, time, _thread, hashlib, threading
sys.path.insert(0, "/h2")
from common import start, stop, burn_until
start(application_name=os.environ.get("APP", "hunt"))
done = threading.Event()
def c_only():
    pass
# Thread whose only callable is a C function: no Python frames on the thread at all.
_thread.start_new_thread(hashlib.pbkdf2_hmac, ("sha256", b"pw", b"salt", int(os.environ.get("ITERS", "3000000"))))
burn_until(time.time() + float(os.environ.get("PHASE", "3")))
time.sleep(1.5)
stop()
print("done", flush=True)
