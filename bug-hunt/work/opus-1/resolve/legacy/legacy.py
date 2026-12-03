"""3.10/3.11: build exact-type non-compact (legacy, wstr-created then readied) str objects via the C API and use them
as co_filename and co_name/co_qualname. Checks the resolver's non-compact branch (strings.rs data pointer)."""
import sys, ctypes, time, types, pyroenv
clk = time.thread_time
api = ctypes.pythonapi
api.PyUnicode_FromUnicode.restype = ctypes.py_object
api.PyUnicode_FromUnicode.argtypes = [ctypes.c_wchar_p, ctypes.c_ssize_t]
api._PyUnicode_Ready.argtypes = [ctypes.py_object]
def legacy(s):
    o = api.PyUnicode_FromUnicode(None, len(s))  # non-compact legacy object, wstr buffer only
    buf = ctypes.cast(ctypes.c_void_p.from_address(id(o) + 56).value if False else None, ctypes.c_void_p)
    # fill via PyUnicode_AsUnicode (returns the wstr buffer) then ready
    api.PyUnicode_AsUnicode.restype = ctypes.c_void_p; api.PyUnicode_AsUnicode.argtypes = [ctypes.py_object]
    p = api.PyUnicode_AsUnicode(o)
    ctypes.memmove(p, ctypes.create_unicode_buffer(s), 4 * len(s))
    api._PyUnicode_Ready(o)
    st = ctypes.c_uint32.from_address(id(o) + 32).value
    print('legacy %r compact=%d ascii=%d kind=%d type=%s' % (o, (st >> 5) & 1, (st >> 6) & 1, (st >> 2) & 7, type(o).__name__))
    return o
fname = legacy('/legacy/fé中\U0001F40D.py')
name = legacy('legacy_éname')
SRC = 'def hot(dur):\n    end = clk() + dur\n    while clk() < end: pass\n'
g = {'clk': clk}
exec(compile(SRC, fname, 'exec'), g)
print('co_filename is legacy object:', g['hot'].__code__.co_filename is fname)
kw = {'co_name': name}
if sys.version_info >= (3, 11): kw['co_qualname'] = name
f2 = types.FunctionType(g['hot'].__code__.replace(**kw), g)
print('co_name is legacy object:', f2.__code__.co_name is name)
pyroenv.start()
g['hot'](1.0)
f2(1.0)
pyroenv.stop()
