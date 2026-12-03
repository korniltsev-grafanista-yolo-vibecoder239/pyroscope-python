# Re-import real pure-Python stdlib modules many times (sys.modules entries removed between rounds) under the profiler.
import os, sys, importlib, time
import pyroscope
IMPL = os.environ.get("IMPL", "Signal")
kw = dict(application_name="freed-code", server_address=os.environ["SERVER"], sample_rate=int(os.environ.get("RATE", "100")),
          upload_interval=60, tags={"run": os.environ["RUN_ID"]})
if IMPL == "Signal":
    kw.update(cpu_implementation=pyroscope.ProfilerImplementation.Signal, signal_timer=getattr(pyroscope.SignalTimer, os.environ.get("TIMER", "CTimer")))
MODS = ["argparse", "email.message", "http.client", "json", "logging", "unittest", "xml.dom.minidom", "configparser",
        "difflib", "pydoc", "tarfile", "zipfile", "smtplib", "imaplib", "ftplib", "turtle", "calendar", "pickletools",
        "_pydecimal", "_pyio", "statistics", "fractions", "inspect", "dataclasses", "typing", "ast", "tokenize", "csv"]
sys.dont_write_bytecode = True
print("configure", pyroscope.configure(**kw), flush=True)
base = set(sys.modules)
end = time.monotonic() + float(os.environ.get("DUR", "8"))
rounds = 0
while time.monotonic() < end:
    for m in MODS:
        try:
            importlib.import_module(m)
        except Exception:
            pass
    for k in list(sys.modules):
        if k not in base:
            del sys.modules[k]
    importlib.invalidate_caches()
    rounds += 1
print("rounds", rounds, "shutdown", pyroscope.shutdown(), flush=True)
