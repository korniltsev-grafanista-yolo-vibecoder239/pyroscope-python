import os, sys, time, pyroscope
def start(**kw):
    impl = os.environ.get("IMPL", "signal")
    timer = os.environ.get("TIMER", "ctimer")
    args = dict(application_name="hunt", server_address="http://127.0.0.1:4040",
                upload_interval=int(os.environ.get("UPLOAD_INTERVAL", "2")),
                sample_rate=int(os.environ.get("RATE", "100")),
                enable_logging=bool(os.environ.get("LOG")))
    if impl == "signal":
        args["cpu_implementation"] = pyroscope.ProfilerImplementation.Signal
        args["signal_timer"] = pyroscope.SignalTimer.CTimer if timer == "ctimer" else pyroscope.SignalTimer.ITimer
    else:
        args["cpu_implementation"] = pyroscope.ProfilerImplementation.PySpy
    args.update(kw)
    r = pyroscope.configure(**args)
    print("configure ->", r, impl, timer, sys.version.split()[0], flush=True)
def stop():
    pyroscope.shutdown()
def burn_until(deadline):
    x = 0
    while time.time() < deadline:
        x += 1
    return x
