# Install a SIGSEGV handler with SA_RESETHAND (like backward-cpp) before configure(), then profile a CPU loop.
import ctypes, os, signal, time, sys, pyroenv
libc = ctypes.CDLL(None, use_errno=True)
HANDLER = ctypes.CFUNCTYPE(None, ctypes.c_int)
def h(sig):
    os._exit(99)
keep = HANDLER(h)
class sigaction_t(ctypes.Structure):
    _fields_ = [('handler', ctypes.c_void_p), ('mask', ctypes.c_ulong * 16), ('flags', ctypes.c_int), ('restorer', ctypes.c_void_p)]
SA_RESETHAND = 0x80000000
if os.environ.get('GT_TRACE') == 'resethand':
    act = sigaction_t(); act.handler = ctypes.cast(keep, ctypes.c_void_p).value; act.flags = ctypes.c_int(SA_RESETHAND).value
    print('sigaction rc', libc.sigaction(signal.SIGSEGV, ctypes.byref(act), None), flush=True)
try:
    pyroenv.start()
    print('configure returned normally', flush=True)
except Exception as e:
    print('configure raised', type(e).__name__, e, flush=True)
def work():
    t = time.process_time()
    while time.process_time() - t < 1.0: pass
work()
time.sleep(0.1)
try:
    pyroenv.stop()
except Exception as e:
    print('shutdown raised', type(e).__name__, e)
