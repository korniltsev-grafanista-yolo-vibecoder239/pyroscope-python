import subprocess, sys, os
def need(*pkgs):
    t = '/tmp/site2'
    subprocess.run([sys.executable, '-m', 'pip', 'install', '-q', '--no-index', '--find-links', '/pkgs', '--target', t, *pkgs], check=True,
                   stderr=subprocess.DEVNULL)
    sys.path.insert(0, t)
