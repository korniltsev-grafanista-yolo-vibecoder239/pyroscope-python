"""Deferred resolution of code objects freed between sampling and resolution.

Each thread k runs a long-lived, statically defined worker_k. worker_k repeatedly exec()s a fresh
module that defines dyn_<k>_<i>(n) (CPU loop), calls it, then drops it, freeing the code object.
Valid complete stacks (root->leaf) are therefore only:
    <module>;main;run;worker_k                       (exec/compile/eval in C)
    <module>;main;run;worker_k;<module>              (the exec'd module body)
    <module>;main;run;worker_k;dyn_<k>_<i>           (same k!)
plus thread bootstrap frames for the worker threads. Anything else (dyn_<j> under worker_k with j!=k,
names of a different shape, a dyn frame with a non-dyn leaf) is a misattributed sample.
Under the ASAN build the resolver's kindasafe read of the freed code object is reported as
heap-use-after-free (the process aborts with the default halt_on_error=1).
"""
import os, re, socket, subprocess, sys, threading, time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import pprofsink  # noqa: E402
import pyroscope  # noqa: E402

TIMER = os.environ.get('SIGNAL_TIMER', 'CTimer')
RATE = int(os.environ.get('SAMPLE_RATE') or 1000)
SECS = float(os.environ.get('SECS') or 10)
NT = int(os.environ.get('NTHREADS') or 4)
OUT = '/tmp/pushes-%d' % os.getpid()
STOP = threading.Event()

s = socket.socket(); s.bind(('127.0.0.1', 0)); PORT = s.getsockname()[1]; s.close()
sink = subprocess.Popen([sys.executable, '-I', os.path.join(HERE, 'pprofsink.py'), 'serve', str(PORT), OUT])
time.sleep(1)

SRC = '''
def dyn_{k}_{i}(n):
    x = 0
    for j in range(n):
        x += j * j
    return x
'''


def make_worker(k):
    def body():
        i = 0
        while not STOP.is_set():
            i += 1
            ns = {}
            exec(compile(SRC.format(k=k, i=i), '<dyn>', 'exec'), ns)
            ns['dyn_%d_%d' % (k, i)](3000)
            del ns
    body.__name__ = body.__qualname__ = 'worker_%d' % k
    body.__code__ = body.__code__.replace(co_name='worker_%d' % k, **({'co_qualname': 'worker_%d' % k} if sys.version_info >= (3, 11) else {}))
    return body


def main():
    assert pyroscope.configure(application_name='repro001', server_address='http://127.0.0.1:%d' % PORT,
                               cpu_implementation=pyroscope.ProfilerImplementation.Signal,
                               signal_timer=getattr(pyroscope.SignalTimer, TIMER), sample_rate=RATE,
                               upload_interval=1)
    ts = [threading.Thread(target=make_worker(k)) for k in range(NT)]
    # optional GIL-free load (HASH_THREADS) that outruns the bounded drain, delaying resolution (see 003)
    import hashlib
    data = b'x' * (1 << 20)
    def hasher():
        while not STOP.is_set():
            hashlib.sha256(data).digest()
    hasher.__qualname__ = hasher.__name__ = 'hasher'
    ts += [threading.Thread(target=hasher) for _ in range(int(os.environ.get('HASH_THREADS') or 0))]
    [t.start() for t in ts]
    time.sleep(SECS)
    STOP.set(); [t.join() for t in ts]
    time.sleep(1.5)
    assert pyroscope.shutdown()
    time.sleep(0.5); sink.terminate(); sink.wait()

    agg, pushes = pprofsink.decode_dir(OUT, name_filter='process_cpu')
    total = sum(agg.values())
    prefix_re = r'Thread\._bootstrap;Thread\._bootstrap_inner;Thread\.run;' if sys.version_info >= (3, 11) else r'_bootstrap;(?:_bootstrap_inner;)+run;'  # 3.10: SDK CTimer hook wraps _bootstrap_inner
    good, bad, other = 0, {}, {}
    for (_, stack), v in agg.items():
        m = re.fullmatch(prefix_re + r'worker_(\d+)(;<module>|;Event.is_set|;is_set|;dyn_(\d+)_\d+)?', stack)
        if m and (m.group(3) is None or m.group(3) == m.group(1)):
            good += v
        elif stack.endswith('hasher') or stack.endswith(';hasher'):
            other[stack] = v
        elif 'worker_' in stack or 'dyn_' in stack or 'hasher' in stack:
            bad[stack] = v
        else:
            other[stack] = v
    print('pushes=%d total_ns=%d good=%.2f%% misattributed=%.2f%% other=%.2f%%' % (
        pushes, total, 100.0 * good / total, 100.0 * sum(bad.values()) / total, 100.0 * sum(other.values()) / total))
    for st, v in sorted(bad.items(), key=lambda kv: -kv[1])[:15]:
        print('  MISATTRIBUTED %10d %s' % (v, st))
    for st, v in sorted(other.items(), key=lambda kv: -kv[1])[:8]:
        print('  other         %10d %s' % (v, st))
    print('RESULT misattributed_ns=%d' % sum(bad.values()))


main()
