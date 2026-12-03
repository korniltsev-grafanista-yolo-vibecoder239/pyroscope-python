"""Code whose co_filename (or co_name/co_qualname) is a str subclass instance. compile() keeps the
subclass object as co_filename on CPython 3.10-3.14. Each scenario burns 1.5 s CPU on one known line."""
import sys, time, types, traceback, pyroenv
clk = time.thread_time

class Path(str):  # e.g. a str-based path/markup/enum type passed to compile()
    pass

SRC = 'def template_render(dur):\n    end = clk() + dur\n    while clk() < end: pass\n'

def run_subclass_filename():
    g = {'clk': clk}
    exec(compile(SRC, Path('/srv/templates/page.html'), 'exec'), g)
    g['template_render'](1.5)

def run_plain_filename():
    g = {'clk': clk}
    exec(compile(SRC, '/srv/templates/page.html', 'exec'), g)
    g['template_render'](1.5)

def named(dur):
    end = clk() + dur
    while clk() < end: pass

def run_subclass_name():
    kw = {'co_name': Path('named')}
    if sys.version_info >= (3, 11):
        kw['co_qualname'] = Path('named')
    types.FunctionType(named.__code__.replace(**kw), globals())(1.5)

pyroenv.start()
run_plain_filename()
run_subclass_filename()
run_subclass_name()
pyroenv.stop()
