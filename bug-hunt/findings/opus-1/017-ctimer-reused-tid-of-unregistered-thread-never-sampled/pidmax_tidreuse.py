# sets the container pid namespace's pid_max to 2000 (per-pidns since Linux 6.14), then runs tidreuse.py
open("/proc/sys/kernel/pid_max", "w").write("2000\n")
import runpy; runpy.run_path("/work/tidreuse.py", run_name="__main__")
