import sys, ctypes, dis
OWN = 74 if sys.version_info >= (3, 14) else 70
class Hot:
    def __init__(self, inspect):
        if inspect:
            f = sys._getframe()
            iframe = ctypes.c_void_p.from_address(id(f) + 24).value
            print('iframe', hex(iframe), 'exe', hex(ctypes.c_void_p.from_address(iframe).value), 'own code', hex(id(f.f_code)), flush=True)
            prev = ctypes.c_void_p.from_address(iframe + 8).value
            exe = ctypes.c_void_p.from_address(prev).value & ~7
            print('prev', hex(prev), 'exe', hex(exe), 'owner', ctypes.c_ubyte.from_address(prev + OWN).value, 'type', hex(ctypes.c_void_p.from_address(exe + 8).value), hex(id(type(f.f_code))), flush=True)
            co = ctypes.cast(exe, ctypes.py_object).value
            print(repr(co.co_name), repr(co.co_qualname), repr(co.co_filename), co.co_firstlineno, flush=True)
            dis.dis(co)
def make(i): return Hot(i)
for _ in range(10): make(False)
make(True)
