import os, time, threading, pyroscope
assert pyroscope.configure(application_name="tags", server_address="http://127.0.0.1:4040", sample_rate=100, upload_interval=10,
    cpu_implementation=getattr(pyroscope.ProfilerImplementation, os.environ.get("IMPL", "Signal")), tags={"env": "prod", "region": "eu"}, report_pid=True,
    report_thread_id=True, report_thread_name=True)
def burn_tagged():
    x = 0; e = time.monotonic() + 1
    while time.monotonic() < e:
        for i in range(2000): x += i
print("add_thread_tag returned", pyroscope.add_thread_tag("endpoint", "/a"))
if True:
    burn_tagged()
print("remove_thread_tag returned", pyroscope.remove_thread_tag("endpoint", "/a"))
pyroscope.shutdown()
print("pid", os.getpid())
