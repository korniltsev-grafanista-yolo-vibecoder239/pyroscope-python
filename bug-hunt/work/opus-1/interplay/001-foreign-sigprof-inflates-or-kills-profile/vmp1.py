# vmprof (SIGPROF + setitimer(ITIMER_PROF) sampler) running alongside pyroscope Signal.
import boot; boot.need('vmprof')
import os, time, tempfile, vmprof, pyroenv
ORDER = os.environ.get('ORDER', 'vmprof_first')
DUR = float(os.environ.get('V_DUR', '4'))
def burn(n):
    x = 0
    for i in range(n):
        x += i
    return x
def work():
    t0 = time.process_time()
    while time.process_time() - t0 < DUR:
        burn(2000)
f = open('/tmp/vm.prof', 'w+b')
if ORDER == 'vmprof_first':
    vmprof.enable(f.fileno(), period=0.001)
    pyroenv.start()
else:
    pyroenv.start()
    vmprof.enable(f.fileno(), period=0.001)
c0 = time.process_time(); work(); c1 = time.process_time()
vmprof.disable()
pyroenv.stop()
print('ORDER', ORDER, 'cpu %.2f' % (c1 - c0), 'vmprof file bytes', os.path.getsize('/tmp/vm.prof'), flush=True)
