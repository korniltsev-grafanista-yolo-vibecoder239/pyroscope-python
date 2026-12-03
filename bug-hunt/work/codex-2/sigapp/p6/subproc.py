import sys, subprocess, os, time, pyroscope
pyroscope.configure(app_name='x', server_address='http://127.0.0.1:1', sample_rate=1000,
    cpu_implementation=pyroscope.ProfilerImplementation.Signal, signal_timer=pyroscope.SignalTimer.ITimer)
t = time.time()
while time.time() - t < 0.2: pass
code = 'import time\nt=time.process_time()\nwhile time.process_time()-t<0.5: pass'
print('subprocess.run rc', subprocess.run([sys.executable, '-c', code]).returncode)
print('subprocess.run preexec_fn rc', subprocess.run([sys.executable, '-c', code], preexec_fn=lambda: None).returncode)
print('os.system rc', os.system(sys.executable + ' -c "import time\nt=time.process_time()\nwhile time.process_time()-t<0.5: pass"'))
pid = os.fork()
if pid == 0:
    os.execv(sys.executable, [sys.executable, '-c', code])
print('fork+execv status', os.waitpid(pid, 0)[1])
