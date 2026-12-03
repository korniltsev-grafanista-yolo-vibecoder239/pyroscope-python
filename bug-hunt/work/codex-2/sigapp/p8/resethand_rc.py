import ctypes, os, signal, logging, pyroscope
logging.basicConfig(level=logging.INFO)
libc = ctypes.CDLL(None)
HANDLER = ctypes.CFUNCTYPE(None, ctypes.c_int); keep = HANDLER(lambda s: os._exit(99))
class sa(ctypes.Structure):
    _fields_ = [('handler', ctypes.c_void_p), ('mask', ctypes.c_ulong * 16), ('flags', ctypes.c_int), ('restorer', ctypes.c_void_p)]
a = sa(); a.handler = ctypes.cast(keep, ctypes.c_void_p).value; a.flags = ctypes.c_int(0x80000000).value
libc.sigaction(signal.SIGSEGV, ctypes.byref(a), None)
rc = pyroscope.configure(app_name='x', server_address='http://127.0.0.1:1', enable_logging=True,
    cpu_implementation=pyroscope.ProfilerImplementation.Signal)
print('configure returned', rc)
