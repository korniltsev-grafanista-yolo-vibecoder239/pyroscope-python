"""ASAN stress scenarios for the Signal CPU profiler.

Usage: python stress.py SCENARIO [seconds]
Env: SIGNAL_TIMER=CTimer|ITimer (default CTimer), SAMPLE_RATE (default 1000), OUT=dir for pushes.
Starts tools/pprofsink.py in a subprocess, profiles the scenario, shuts down, then prints the decoded
profile (complete root->leaf stacks with weights) and a machine-readable SUMMARY line.
"""
import asyncio, gc, os, random, subprocess, sys, threading, time, socket

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, '..', 'tools'))
import pprofsink  # noqa: E402
import pyroscope  # noqa: E402

SCEN = sys.argv[1]
SECS = float(sys.argv[2]) if len(sys.argv) > 2 else 15.0
TIMER = os.environ.get('SIGNAL_TIMER', 'CTimer')
RATE = int(os.environ.get('SAMPLE_RATE', '1000'))
OUT = os.environ.get('OUT', '/tmp/pushes-%s-%d' % (SCEN, os.getpid()))
STOP = threading.Event()


def free_port():
    s = socket.socket(); s.bind(('127.0.0.1', 0)); p = s.getsockname()[1]; s.close(); return p


PORT = free_port()
sink = subprocess.Popen([sys.executable, '-I', os.path.join(HERE, '..', 'tools', 'pprofsink.py'), 'serve', str(PORT), OUT],
                        env={k: v for k, v in os.environ.items() if not k.startswith('PYTHONPATH')})
time.sleep(1.0)


def configure(**kw):
    args = dict(application_name='asan-stress', server_address='http://127.0.0.1:%d' % PORT,
                cpu_implementation=pyroscope.ProfilerImplementation.Signal,
                signal_timer=getattr(pyroscope.SignalTimer, TIMER), sample_rate=RATE,
                upload_interval=1, enable_logging=bool(os.environ.get('LOG')))
    if os.environ.get('MEM'):
        args.update(mem_enabled=True, mem_heap_sample_size=int(os.environ.get('MEM')))
    args.update(kw)
    ok = pyroscope.configure(**args)
    assert ok, 'configure failed'


def burn(n=20000):
    x = 0
    for i in range(n):
        x += i * i
    return x


# ---------------------------------------------------------------- scenarios
def s_threads():
    def worker():
        while not STOP.is_set():
            burn()
    ts = [threading.Thread(target=worker) for _ in range(int(os.environ.get('NTHREADS') or 32))]
    [t.start() for t in ts]
    time.sleep(SECS); STOP.set(); [t.join() for t in ts]


def s_churn():
    def short():
        burn(3000)
    end = time.time() + SECS
    n = 0
    while time.time() < end:
        ts = [threading.Thread(target=short) for _ in range(8)]
        [t.start() for t in ts]
        [t.join() for t in ts]
        n += 8
    print('churned threads', n)


def s_churn_daemon():
    # threads that exit without join, overlapping
    end = time.time() + SECS
    n = 0
    while time.time() < end:
        threading.Thread(target=burn, args=(2000,), daemon=True).start()
        n += 1
        if threading.active_count() > 40:
            time.sleep(0.001)
    print('daemon threads', n)


def s_restart():
    # configure/shutdown cycles while threads burn
    def worker():
        while not STOP.is_set():
            burn()
    ts = [threading.Thread(target=worker) for _ in range(4)]
    [t.start() for t in ts]
    end = time.time() + SECS
    n = 0
    while time.time() < end:
        configure()
        time.sleep(random.uniform(0, 0.05))
        assert pyroscope.shutdown()
        n += 1
    configure()  # leave one running for the final upload
    time.sleep(1.5)
    STOP.set(); [t.join() for t in ts]
    print('restart cycles', n)


def s_restart_churn():
    # restart cycles while threads are being created and destroyed
    def churner():
        while not STOP.is_set():
            ts = [threading.Thread(target=burn, args=(2000,)) for _ in range(4)]
            [t.start() for t in ts]
            [t.join() for t in ts]
    c = [threading.Thread(target=churner) for _ in range(3)]
    [t.start() for t in c]
    end = time.time() + SECS
    n = 0
    while time.time() < end:
        configure()
        time.sleep(random.uniform(0, 0.02))
        assert pyroscope.shutdown()
        n += 1
    configure(); time.sleep(1.5)
    STOP.set(); [t.join() for t in c]
    print('restart cycles', n)


def rec(n):
    if n == 0:
        return burn(5000)
    return rec(n - 1)


def s_deep():
    depth = int(os.environ.get('DEPTH') or 200)
    sys.setrecursionlimit(max(1000, depth + 100))
    end = time.time() + SECS
    while time.time() < end:
        rec(depth)


def s_deep_var():
    # depth oscillates, frames pushed and popped constantly; includes >MAX_FRAMES
    sys.setrecursionlimit(20000)
    end = time.time() + SECS
    while time.time() < end:
        rec(random.randint(0, 600))


def gen_chain(n):
    if n == 0:
        for i in range(200):
            yield burn(500)
        return
    yield from gen_chain(n - 1)


def s_generators():
    def worker():
        while not STOP.is_set():
            for _ in gen_chain(random.randint(0, 30)):
                pass
            # abandoned generators: started then dropped (freed generator frames)
            g = gen_chain(5); next(g); del g
            gens = [(burn(100) for _ in range(3)) for _ in range(50)]
            for g in gens:
                next(g)
            del gens
    ts = [threading.Thread(target=worker) for _ in range(4)]
    [t.start() for t in ts]
    time.sleep(SECS); STOP.set(); [t.join() for t in ts]


async def acoro(n):
    if n == 0:
        burn(2000)
        await asyncio.sleep(0)
        return 1
    return await acoro(n - 1)


async def amain():
    end = time.time() + SECS
    while time.time() < end:
        await asyncio.gather(*[acoro(random.randint(0, 20)) for _ in range(50)])
        tasks = [asyncio.ensure_future(acoro(10)) for _ in range(20)]
        await asyncio.sleep(0)
        for t in tasks[::2]:
            t.cancel()
        await asyncio.gather(*tasks, return_exceptions=True)


def s_asyncio():
    ts = [threading.Thread(target=lambda: asyncio.run(amain())) for _ in range(3)]
    [t.start() for t in ts]
    asyncio.run(amain())
    [t.join() for t in ts]


def raiser(n):
    if n == 0:
        burn(500)
        raise ValueError('x' * 10)
    try:
        return raiser(n - 1)
    finally:
        burn(50)


def s_exceptions():
    def worker():
        while not STOP.is_set():
            try:
                raiser(random.randint(0, 50))
            except ValueError:
                pass
    ts = [threading.Thread(target=worker) for _ in range(4)]
    [t.start() for t in ts]
    time.sleep(SECS); STOP.set(); [t.join() for t in ts]


def s_gc():
    class Node:
        def __init__(self):
            self.ref = self
            self.data = [object() for _ in range(5)]

        def __del__(self):
            burn(20)
    def worker():
        while not STOP.is_set():
            l = [Node() for _ in range(2000)]
            del l
            gc.collect()
    ts = [threading.Thread(target=worker) for _ in range(4)]
    [t.start() for t in ts]
    time.sleep(SECS); STOP.set(); [t.join() for t in ts]


SRC = '''
def {name}(n):
    x = 0
    for i in range(n):
        x += i * i
    return x
'''


def s_codechurn():
    # dynamically created code objects that are freed right after use: deferred resolution
    # reads code objects (qualname/filename/linetable) after they may have been freed.
    def worker(k):
        i = 0
        while not STOP.is_set():
            i += 1
            name = 'dyn_%d_%d_%s' % (k, i, 'q' * random.randint(0, 40))
            ns = {}
            exec(compile(SRC.format(name=name), '<dyn-%d-%d>' % (k, i), 'exec'), ns)
            ns[name](random.randint(200, 3000))
            del ns
            f = eval('lambda n: sum(j*j for j in range(n))')
            f(random.randint(100, 2000))
            del f
    ts = [threading.Thread(target=worker, args=(k,)) for k in range(int(os.environ.get('NTHREADS') or 4))]
    [t.start() for t in ts]
    time.sleep(SECS); STOP.set(); [t.join() for t in ts]


def s_codechurn_main():
    # single-threaded variant, the main thread runs the dynamic code
    end = time.time() + SECS
    i = 0
    while time.time() < end:
        i += 1
        name = 'dyn_%d' % i
        ns = {}
        exec(compile(SRC.format(name=name), '<dyn-%d>' % i, 'exec'), ns)
        ns[name](random.randint(200, 3000))
        del ns


def s_callbacks():
    def cb(x):
        return x * x
    def worker():
        while not STOP.is_set():
            list(map(cb, range(10000)))
            sorted(range(5000), key=cb)
    ts = [threading.Thread(target=worker) for _ in range(4)]
    [t.start() for t in ts]
    time.sleep(SECS); STOP.set(); [t.join() for t in ts]


def s_pysignals():
    # Python-level signal handlers run between bytecodes, while SIGPROF is sampling
    import signal as sig
    hits = [0]
    def h(*a):
        hits[0] += 1
        burn(200)
    sig.signal(sig.SIGALRM, h)
    sig.setitimer(sig.ITIMER_REAL, 0.001, 0.001)
    end = time.time() + SECS
    while time.time() < end:
        rec(30)
    sig.setitimer(sig.ITIMER_REAL, 0)
    print('python signal handler hits', hits[0])


def s_fork():
    def worker():
        while not STOP.is_set():
            burn()
    ts = [threading.Thread(target=worker) for _ in range(2)]
    [t.start() for t in ts]
    end = time.time() + SECS
    n = 0
    while time.time() < end:
        pid = os.fork()
        if pid == 0:
            burn(50000)
            os._exit(0)
        os.waitpid(pid, 0)
        n += 1
    STOP.set(); [t.join() for t in ts]
    print('forks', n)


def s_mixed():
    fns = [s_generators, s_exceptions, s_codechurn, s_callbacks]
    ts = [threading.Thread(target=f) for f in fns]
    [t.start() for t in ts]
    [t.join() for t in ts]


def s_subinterp():
    from concurrent import interpreters
    end = time.time() + SECS
    n = 0
    while time.time() < end:
        interp = interpreters.create()
        interp.exec('''
def f(n):
    x = 0
    for i in range(n):
        x += i * i
    return x
for _ in range(20):
    f(20000)
''')
        interp.close()
        n += 1
    print('subinterpreters', n)


def s_subinterp_threads():
    from concurrent import interpreters
    def worker():
        while not STOP.is_set():
            interp = interpreters.create()
            interp.exec('''
def f(n):
    x = 0
    for i in range(n):
        x += i * i
    return x
for _ in range(10):
    f(20000)
''')
            interp.close()
    ts = [threading.Thread(target=worker) for _ in range(3)]
    [t.start() for t in ts]
    time.sleep(SECS); STOP.set(); [t.join() for t in ts]


def s_concurrent_lifecycle():
    # several threads race configure()/shutdown() while burner and churner threads run
    import collections
    cnt = collections.Counter(); lock = threading.Lock()
    def burner():
        while not STOP.is_set():
            burn(5000)
    def churner():
        while not STOP.is_set():
            t = threading.Thread(target=burn, args=(3000,)); t.start(); t.join()
    def hammer():
        c = s = 0
        while not STOP.is_set():
            try:
                configure()
                c += 1
            except AssertionError:
                pass
            time.sleep(random.uniform(0, 0.01))
            if pyroscope.shutdown():
                s += 1
        with lock:
            cnt['configured'] += c; cnt['shutdown'] += s
    bg = [threading.Thread(target=burner) for _ in range(2)] + [threading.Thread(target=churner) for _ in range(2)]
    hs = [threading.Thread(target=hammer) for _ in range(4)]
    [t.start() for t in bg + hs]
    time.sleep(SECS); STOP.set(); [t.join() for t in bg + hs]
    print('lifecycle counters', dict(cnt))
    pyroscope.shutdown()
    configure()


def s_tracing():
    # sys.settrace on some threads, sys.monitoring LINE/CALL events on others (3.12+), toggled on and off repeatedly
    def tracer(frame, event, arg):
        return tracer
    def traced_worker():
        while not STOP.is_set():
            sys.settrace(tracer); rec(20); sys.settrace(None); rec(20)
    def monitored_worker():
        m = getattr(sys, 'monitoring', None)
        if m is None:
            return traced_worker()
        while not STOP.is_set():
            m.use_tool_id(3, 'stress') if m.get_tool(3) is None else None
            m.register_callback(3, m.events.LINE, lambda code, line: None)
            m.set_events(3, m.events.LINE | m.events.CALL)
            rec(20)
            m.set_events(3, 0)
            rec(20)
    ts = [threading.Thread(target=traced_worker) for _ in range(2)] + [threading.Thread(target=monitored_worker) for _ in range(2)]
    [t.start() for t in ts]
    time.sleep(SECS); STOP.set(); [t.join() for t in ts]


def main():
    configure() if SCEN not in ('restart', 'restart_churn', 'concurrent_lifecycle') else None
    t0 = time.process_time(); w0 = time.time()
    globals()['s_' + SCEN]()
    cpu = time.process_time() - t0; wall = time.time() - w0
    time.sleep(1.5)
    assert pyroscope.shutdown()
    time.sleep(0.5)
    sink.terminate(); sink.wait()
    agg, pushes = pprofsink.decode_dir(OUT, name_filter='process_cpu')
    tot = sum(agg.values())
    dropped = {k: v for (n, k), v in agg.items() if k.startswith('[dropped')}
    print('decoded profile: pushes=%d total_ns=%d process_cpu_s=%.2f wall_s=%.2f' % (pushes, tot, cpu, wall))
    for (n, k), v in agg.most_common(int(os.environ.get('TOP') or 25)):
        print('  %12d %5.1f%% %s' % (v, 100.0 * v / max(tot, 1), k))
    print('SUMMARY scen=%s timer=%s rate=%d total_s=%.2f cpu_s=%.2f ratio=%.2f stacks=%d dropped=%s' % (
        SCEN, TIMER, RATE, tot / 1e9, cpu, tot / 1e9 / max(cpu, 1e-9), len(agg), dropped))


if __name__ == '__main__':
    try:
        main()
    finally:
        if sink.poll() is None:
            sink.kill()
