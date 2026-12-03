"""Registry scan: each scenario burns DUR s of CPU in a uniquely named w_* function; per-thread thread_time vs profile."""
import os, sys, time, json, threading, asyncio, concurrent.futures as cf
import pyroscope
TIMER = os.environ.get("TIMER", "CTimer"); IMPL = os.environ.get("IMPL", "Signal"); DUR = float(os.environ.get("DUR", "0.5"))
RESULT = os.environ.get("RESULT", "/out/result.json"); results = {}
def burn(stop):
    x = 0
    while time.monotonic() < stop:
        for i in range(2000): x += i * i
def rec(name, fn):
    t0 = time.thread_time(); fn(time.monotonic() + DUR); results[name] = {"cpu_ns": int((time.thread_time() - t0) * 1e9)}
def w_pool_pre(): rec("w_pool_pre", burn)
def w_pool_reuse(): rec("w_pool_reuse", burn)
def w_timer(): rec("w_timer", burn)
def w_raise(): rec("w_raise", burn); raise ValueError("boom")
def w_sysexit(): rec("w_sysexit", burn); sys.exit(3)
def w_tothread(): rec("w_tothread", burn)
def w_settrace(): rec("w_settrace", burn)
def w_after_settrace(): rec("w_after_settrace", burn)
def w_across(): rec("w_across", burn)
def w_s1thread(): rec("w_s1thread", burn)
def w_after_raise(): rec("w_after_raise", burn)
def w_executor(): rec("w_executor", burn)
class Sub(threading.Thread):
    def start(self): super().start()
    def run(self): w_subcls()
def w_subcls(): rec("w_subcls", burn)
def configure():
    assert pyroscope.configure(application_name="reg", server_address="http://127.0.0.1:4040", sample_rate=100,
        upload_interval=10, cpu_implementation=getattr(pyroscope.ProfilerImplementation, IMPL),
        signal_timer=getattr(pyroscope.SignalTimer, TIMER))
def run_thread(fn):
    t = threading.Thread(target=fn); t.start(); t.join()
threading.excepthook = lambda a: None
pool = cf.ThreadPoolExecutor(2); pool.submit(lambda: None).result(); pool.submit(lambda: None).result()
ev_across = threading.Event()
def across(): ev_across.wait(); w_across()
t_across = threading.Thread(target=across); t_across.start()
configure()
f = pool.submit(w_pool_pre); f.result()
t = threading.Timer(0.01, w_timer); t.start(); t.join()
run_thread(w_raise)
run_thread(w_sysexit)
s = Sub(); s.start(); s.join()
asyncio.run(asyncio.to_thread(w_tothread))
def hook(frame, event, arg):
    threading.current_thread(); return None
threading.settrace(hook); run_thread(w_settrace); threading.settrace(None)
run_thread(w_after_settrace)
ev_s1 = threading.Event()
def s1(): ev_s1.wait(); w_s1thread()
t_s1 = threading.Thread(target=s1); t_s1.start()
time.sleep(0.3)
pyroscope.shutdown()
configure()
ev_across.set(); t_across.join()
ev_s1.set(); t_s1.join()
pool.submit(w_pool_reuse).result()
run_thread(w_after_raise)
async def ex():
    await asyncio.get_running_loop().run_in_executor(None, w_executor)
asyncio.run(ex())
time.sleep(0.3)
pyroscope.shutdown()
results["_process"] = {"cpu_ns": 0, "wall_ns": 0, "py": sys.version, "timer": TIMER, "rate": 100, "impl": IMPL, "spec": ["reg"], "upload": 10}
json.dump(results, open(RESULT, "w"), indent=1)
