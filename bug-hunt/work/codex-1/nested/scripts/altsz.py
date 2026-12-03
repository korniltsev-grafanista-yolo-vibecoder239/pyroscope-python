import ctypes, faulthandler, signal
class SS(ctypes.Structure): _fields_=[("sp",ctypes.c_void_p),("flags",ctypes.c_int),("size",ctypes.c_size_t)]
libc=ctypes.CDLL(None); s=SS()
faulthandler.register(signal.SIGUSR2)
libc.sigaltstack(None, ctypes.byref(s)); print("altstack", hex(s.sp or 0), s.size, s.flags)
