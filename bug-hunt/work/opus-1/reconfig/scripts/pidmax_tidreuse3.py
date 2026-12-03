open("/proc/sys/kernel/pid_max", "w").write("2000\n")
import runpy; runpy.run_path("/work/tidreuse3.py", run_name="__main__")
