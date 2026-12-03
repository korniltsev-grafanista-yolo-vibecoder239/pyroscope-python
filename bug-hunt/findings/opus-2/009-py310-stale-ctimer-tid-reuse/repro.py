"""Python 3.10 + CTimer: a thread that was already running when pyroscope was imported is never unregistered when it exits
(the _bootstrap_inner wrapper only applies to threads started after the hook), so its timer entry stays in the Timer map.
When the kernel later reuses that tid for a new threading.Thread, thread_created() finds the stale entry and arms nothing:
the new thread is never sampled. Tid reuse is forced with /proc/sys/kernel/ns_last_pid (needs CAP_SYS_ADMIN in the pid ns).
REUSE=0 is the control (new thread gets a fresh tid)."""
import os, socket, subprocess, sys, threading, time
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import pprofsink
REUSE = os.environ.get('REUSE', '1') == '1'
release = threading.Event(); started = threading.Event()
def old_worker():
    started.set(); release.wait()
old = threading.Thread(target=old_worker); old.start(); started.wait()
import pyroscope  # noqa: E402  (imported after the old thread started, as in an app that imports late)
s = socket.socket(); s.bind(('127.0.0.1', 0)); PORT = s.getsockname()[1]; s.close()
sink = subprocess.Popen([sys.executable, '-I', os.path.join(HERE, 'pprofsink.py'), 'serve', str(PORT), '/tmp/p']); time.sleep(1)
assert pyroscope.configure(application_name='r005', server_address='http://127.0.0.1:%d' % PORT, upload_interval=1,
                           cpu_implementation=pyroscope.ProfilerImplementation.Signal, signal_timer=pyroscope.SignalTimer.CTimer)
old_tid = old.native_id
timers_before = open('/proc/self/timers').read().count('signal:')
release.set(); old.join(); time.sleep(0.2)
cpu = {}
def new_worker():
    t = time.thread_time()
    while time.thread_time() - t < 2:
        sum(i for i in range(100))
    cpu['new'] = time.thread_time() - t
if REUSE:
    with open('/proc/sys/kernel/ns_last_pid', 'w') as f:
        f.write(str(old_tid - 1))
new = threading.Thread(target=new_worker); new.start(); new.join()
time.sleep(1.5); pyroscope.shutdown(); time.sleep(0.5); sink.terminate(); sink.wait()
agg, n = pprofsink.decode_dir('/tmp/p', name_filter='process_cpu')
w = sum(v for (_, k), v in agg.items() if ';new_worker' in k)
print('python=%s REUSE=%d old_tid=%d new_tid=%d posix_timers_while_old_alive=%d new_thread_cpu=%.2fs sampled_new_worker=%.2fs' % (
    sys.version.split()[0], REUSE, old_tid, new.native_id, timers_before, cpu['new'], w / 1e9))
for (_, k), v in agg.most_common(4):
    print('    %10d %s' % (v, k))
