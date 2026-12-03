# App SIGSEGV handler (SA_NODEFER, longjmp recovery) installed BEFORE configure, as AGENTS.md requires.
import ctypes, os, sys, time
lib = ctypes.CDLL(os.path.join(os.path.dirname(os.path.abspath(__file__)), "segvlib.so"))
assert lib.install(0, 0) == 0
use_sig = os.environ.get("JMP", "long") == "siglong"
prof = os.environ.get("NOPROF") != "1"
if prof:
    import pyroenv; pyroenv.start()
def spin(s):
    t = time.process_time() + s
    while time.process_time() < t: pass
def phase_a_before_probe(): spin(2)
def phase_b_after_probe(): spin(2)
phase_a_before_probe()
r = lib.probe(ctypes.c_void_p(8), use_sig)
print(f"probe recovered={r} count={lib.recovered_count()} SIGPROF blocked after recovery={lib.sigprof_blocked()} jmp={'siglongjmp' if use_sig else 'longjmp'} prof={prof}", flush=True)
phase_b_after_probe()
if prof: pyroenv.stop()
