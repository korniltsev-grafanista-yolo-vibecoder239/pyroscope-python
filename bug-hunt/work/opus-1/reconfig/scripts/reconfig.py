"""Multi-session reconfig workload. SESSIONS env: ';'-separated session specs 'impl,timer,rate,line[,tag]'
e.g. 'signal,ctimer,100,last;signal,itimer,1000,first'. Roles: main, P (started before session 1, runs all
sessions), L<k> (started during session k, keeps running to the end), M<k> (started while stopped before session k),
E<k> (started during session k, exits while stopped after it). Each role burns DUR s per session in w_<role>_<k>."""
import os, sys, time, json, threading
import pyroscope
SESS = [s.split(",") for s in os.environ["SESSIONS"].split(";")]
DUR = float(os.environ.get("DUR", "1.5")); RESULT = os.environ.get("RESULT", "/out/result.json")
def burn(stop):
    x = 0
    while time.monotonic() < stop:
        for i in range(2000): x += i * i
NS = len(SESS)
roles_by_session = {}  # k -> list of roles burning in session k
F = {}
def fn(role, k):
    name = "w_%s_%d" % (role, k)
    if name not in F:
        g = {"burn": burn}
        exec("def %s(stop):\n    burn(stop)\n" % name, g)
        F[name] = g[name]
    return F[name]
results = {}
start_ev = [threading.Event() for _ in range(NS + 1)]
done = {}  # (role,k) -> event
def do_phase(role, k):
    t0 = time.thread_time(); fn(role, k)(time.monotonic() + DUR)
    results["%s/%d" % (role, k)] = time.thread_time() - t0
def worker(role, sessions):
    for k in sessions:
        start_ev[k].wait()
        do_phase(role, k)
        done[(role, k)].set()
threads = {}
def plan(role, sessions):
    for k in sessions:
        done[(role, k)] = threading.Event()
        roles_by_session.setdefault(k, []).append(role)
def spawn(role, sessions):
    plan(role, sessions)
    t = threading.Thread(target=worker, args=(role, sessions), name=role); t.start(); threads[role] = t
spawn("P", list(range(NS)))
time.sleep(0.2)
for k, spec in enumerate(SESS):
    impl, timer, rate, line = spec[:4]
    if k > 0:
        spawn("M%d" % k, list(range(k, NS)))   # started while stopped
        time.sleep(0.3)
    kw = dict(application_name="s%d" % k, server_address="http://127.0.0.1:4040", sample_rate=int(rate),
              upload_interval=10, tags={"sess": "s%d" % k, "only%d" % k: "y"}, report_pid=(k % 2 == 1),
              line_no={"last": pyroscope.LineNo.LastInstruction, "first": pyroscope.LineNo.First, "none": pyroscope.LineNo.NoLine}[line],
              cpu_implementation={"signal": pyroscope.ProfilerImplementation.Signal, "pyspy": pyroscope.ProfilerImplementation.PySpy}[impl])
    if impl == "signal":
        kw["signal_timer"] = {"ctimer": pyroscope.SignalTimer.CTimer, "itimer": pyroscope.SignalTimer.ITimer}[timer]
    assert pyroscope.configure(**kw)
    time.sleep(0.1)
    spawn("L%d" % k, list(range(k, NS)))
    spawn("E%d" % k, [k])
    plan("main", [k])
    start_ev[k].set()
    do_phase("main", k); done[("main", k)].set()
    for role in roles_by_session[k]:
        done[(role, k)].wait()
    time.sleep(0.05)
    assert pyroscope.shutdown()
    threads["E%d" % k].join()   # exits while stopped
    time.sleep(0.2)
for t in threads.values(): t.join()
results["_sess"] = SESS; results["_py"] = sys.version
json.dump(results, open(RESULT, "w"), indent=1)
print("done", sys.version.split()[0])
