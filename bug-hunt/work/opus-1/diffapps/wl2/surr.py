import os, time, pyroenv
# filename as Python sees a path with undecodable bytes on a UTF-8 system (os.fsdecode -> surrogateescape)
fname = os.fsdecode(b'/srv/caf\xe9/app.py')
src = "def hot(t):\n    while time.process_time() < t:\n        pass\n"
ns = {'time': time}
exec(compile(src, fname, 'exec'), ns)
good = {'time': time}
exec(compile(src, '/srv/cafe/app.py', 'exec'), good)
pyroenv.start()
ns['hot'](time.process_time() + 2)
good['hot'](time.process_time() + 2)
pyroenv.stop()
print('fname repr', ascii(fname))
