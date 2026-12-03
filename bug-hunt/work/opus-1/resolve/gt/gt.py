"""Ground-truth workload for deferred name/line resolution. Usage: python gt.py OUT_JSON [scenario...]"""
import sys, os, functools, types, asyncio, itertools, importlib
import pyroenv
from gtlib import gt, done, dump, clk, PY311, DUR

PY312 = sys.version_info >= (3, 12)
TMP = '/tmp/gtmods'
os.makedirs(TMP, exist_ok=True)
sys.path.insert(0, TMP)


def plain_hot():
    end = gt('plain')
    while clk() < end: pass


def s_plain():
    plain_hot()


def ml_hot(a, b):
    end = gt('multiline_call')
    while clk() < end: pass


def s_multiline_call():
    return ml_hot(
        1,
        2,
    )


class Chain:
    def a(self):
        return self

    def hot(self):
        end = gt('chained_call')
        while clk() < end: pass


def s_chained_call():
    obj = Chain()
    return (obj
            .a()
            .hot())


def s_closure():
    captured = DUR

    def inner():
        end = gt('closure') - DUR + captured
        while clk() < end: pass
    inner()


def deco(fn):
    @functools.wraps(fn)
    def wrapper(*a, **k):
        return fn(*a, **k)
    return wrapper


@deco
@deco
def decorated_hot():
    end = gt('decorated')
    while clk() < end: pass


def s_decorated():
    decorated_hot()


def lam_hot():
    end = gt('lambda')
    while clk() < end: pass


def s_lambda():
    f = lambda: lam_hot()
    f()


def s_class_body():
    class Body:
        end = gt('class_body')
        while clk() < end: pass


def s_module():
    with open(os.path.join(TMP, 'gt_hotmod.py'), 'w') as f:
        f.write('from gtlib import gt, clk\n\nend = gt("module_level")\nwhile clk() < end: pass\n')
    importlib.import_module('gt_hotmod')


def s_exec_string():
    exec('end = gt("exec_string")\nwhile clk() < end: pass\n', {'gt': gt, 'clk': clk})


def s_exec_compiled_custom():
    code = compile('\n\nend = gt("exec_custom_file")\nwhile clk() < end: pass\n', '/virtual/dir/custom_file.py', 'exec')
    exec(code, {'gt': gt, 'clk': clk})


def s_eval():
    g = {'gt': gt, 'clk': clk}
    exec('def evalhot():\n    end = gt("eval")\n    while clk() < end: pass\n', g)
    eval('evalhot()', g)


def s_unicode_filename():
    code = compile('def uf():\n    end = gt("unicode_filename")\n    while clk() < end: pass\nuf()\n',
                   '/virtual/ünï/中文/\U0001F40D\U00020000.py', 'exec')
    exec(code, {'gt': gt, 'clk': clk})


def s_latin1_name():
    def café_été():
        end = gt('latin1_name')
        while clk() < end: pass
    café_été()


def s_ucs2_name():
    def 中文函数():
        end = gt('ucs2_name')
        while clk() < end: pass
    中文函数()


def s_ucs4_name():
    g = {'gt': gt, 'clk': clk}
    exec('def \U00020000\U00020001():\n    end = gt("ucs4_name")\n    while clk() < end: pass\n', g)
    g['\U00020000\U00020001']()


def renamed_template():
    end = gt('renamed_emoji')
    while clk() < end: pass


def s_renamed_emoji():
    co = renamed_template.__code__
    kw = {'co_name': '\U0001F40D snake é'}
    if PY311:
        kw['co_qualname'] = '\U0001F40D.qual 中'
    f = types.FunctionType(co.replace(**kw), globals())
    f()


def empty_template():
    end = gt('empty_name')
    while clk() < end: pass


def s_empty_name():
    co = empty_template.__code__
    kw = {'co_name': ''}
    if PY311:
        kw['co_qualname'] = ''
    types.FunctionType(co.replace(**kw), globals())()


def longname_template():
    end = gt(LABEL)
    while clk() < end: pass


def _renamed(n, label):
    co = longname_template.__code__
    name = ('n' * (n - 1)) + 'Z'
    kw = {'co_name': name}
    if PY311:
        kw['co_qualname'] = name
    g = dict(globals())
    g['LABEL'] = label
    return types.FunctionType(co.replace(**kw), g)


def s_long_name_4096():
    _renamed(4096, 'long_name_4096')()


def s_long_name_4097():
    _renamed(4097, 'long_name_4097')()


def s_long_filename():
    code = compile('def lf():\n    end = gt("long_filename")\n    while clk() < end: pass\nlf()\n',
                   '/' + 'd' * 3000 + '/' + 'é' * 1000 + '.py', 'exec')
    exec(code, {'gt': gt, 'clk': clk})


def s_genexpr():
    line = sys._getframe().f_lineno + 3
    name = 's_genexpr.<locals>.<genexpr>' if PY311 else '<genexpr>'
    end = gt('genexpr', extra=[(name, __file__, line, line)])
    any(clk() >= end for _ in itertools.count())


def s_listcomp():
    line = sys._getframe().f_lineno + 4
    extra = [] if PY312 else [(('s_listcomp.<locals>.<listcomp>' if PY311 else '<listcomp>'), __file__, line, line)]
    gt('listcomp', leaf_delta=2, extra=extra)
    n = 0
    [n for n in range(N_LISTCOMP) if n * n % 7 == 3]
    done('listcomp')


def gen_hot():
    end = gt('generator')
    while clk() < end: pass
    yield 1


def s_generator():
    for _ in gen_hot():
        pass


async def coro_inner():
    end = gt('coroutine')
    while clk() < end: pass


async def coro_outer():
    await coro_inner()


def s_coroutine():
    asyncio.run(coro_outer())


async def agen_hot():
    end = gt('async_generator')
    while clk() < end: pass
    yield 1


async def agen_consumer():
    async for _ in agen_hot():
        pass


def s_async_generator():
    asyncio.run(agen_consumer())


def _gen_func(name, label, body_lines, prefix_lines=0, filename='<generated>'):
    src = '\n' * prefix_lines + 'def %s():\n' % name + ''.join('    %s\n' % l for l in body_lines)
    src += '    end = gt(%r)\n    while clk() < end: pass\n' % label
    g = {'gt': gt, 'clk': clk}
    exec(compile(src, filename, 'exec'), g)
    return g[name]


def s_gap_200():
    # blank-line gap of 200 lines: one line delta > 127
    _gen_func('gap200', 'gap_200', [''] * 200 + ['x = 1'], filename='/gen/gap200.py')()


def s_gap_70000():
    _gen_func('gap70000', 'gap_70000', ['x = 1'] + [''] * 70000 + ['y = 2'], filename='/gen/gap70000.py')()


def s_firstline_100000():
    _gen_func('fl100000', 'firstline_100000', ['x = 1'], prefix_lines=100000, filename='/gen/fl100000.py')()


def s_many_statements():
    # many lines with code, hot loop at a large bytecode offset (> 64 KiB on all versions)
    _gen_func('many', 'many_statements', ['v%d = %d' % (i % 50, i) for i in range(20000)], filename='/gen/many.py')()


def s_extended_arg():
    body = ['v%d = %d.5' % (i, i) for i in range(400)]
    src = 'def ext():\n' + ''.join('    %s\n' % l for l in body)
    src += '    end = gt("extended_arg") - %r + v399 - 399.5\n    while clk() < end + v398 - 398.5: pass\n' % DUR
    src = src.replace('- %r + v399 - 399.5' % DUR, '')
    g = {'gt': gt, 'clk': clk}
    exec(compile(src, '/gen/ext.py', 'exec'), g)
    g['ext']()


def no_lines_template():
    end = gt('no_line_table')
    while clk() < end: pass


def s_no_line_table():
    co = no_lines_template.__code__
    types.FunctionType(co.replace(co_linetable=b''), globals())()


def s_replaced_code():
    def a():
        pass

    def b():
        end = gt('replaced_code', depth=1)
        while clk() < end: pass
    a.__code__ = b.__code__
    a()


def recurse(n):
    if n:
        return recurse(n - 1)
    end = gt('recursion_50')
    while clk() < end: pass


def s_recursion_50():
    recurse(50)


def s_sorted_key():
    def key(x):
        end = gt('sorted_key')
        while clk() < end: pass
        return x
    sorted([1], key=key)


class Meta(type):
    def __call__(cls, *a):
        return super().__call__(*a)


class WithInit(metaclass=Meta):
    def __init__(self):
        end = gt('metaclass_init')
        while clk() < end: pass


def s_metaclass_init():
    WithInit()


class Prop:
    @property
    def value(self):
        end = gt('property')
        while clk() < end: pass
        return 1


def s_property():
    return Prop().value


class StrSub(str):
    pass


def s_str_subclass_filename():
    code = compile('def sf():\n    end = gt("str_subclass_filename")\n    while clk() < end: pass\nsf()\n',
                   StrSub('/virtual/subclass_file.py'), 'exec')
    exec(code, {'gt': gt, 'clk': clk})


def subname_template():
    end = gt('str_subclass_name')
    while clk() < end: pass


def s_str_subclass_name():
    co = subname_template.__code__
    kw = {'co_name': StrSub('subname')}
    if PY311:
        kw['co_qualname'] = StrSub('subname.qual')
    types.FunctionType(co.replace(**kw), globals())()


class InitHot:
    def __init__(self):
        end = gt('init_specialized')
        while clk() < end: pass


def s_init_specialized():
    for _ in range(1):
        InitHot()


class GetItem:
    def __getitem__(self, k):
        end = gt('getitem')
        while clk() < end: pass


def s_getitem():
    GetItem()[0]


class Add:
    def __add__(self, o):
        end = gt('binop_dunder')
        while clk() < end: pass


def s_binop_dunder():
    Add() + 1


class GetAttribute:
    def __getattribute__(self, n):
        end = gt('getattribute')
        while clk() < end: pass


def s_getattribute():
    GetAttribute().x


def s_except_block():
    try:
        raise ValueError
    except ValueError:
        end = gt('except_block')
        while clk() < end: pass


def s_finally_block():
    try:
        pass
    finally:
        end = gt('finally_block')
        while clk() < end: pass


class Ctx:
    def __enter__(self):
        end = gt('with_enter')
        while clk() < end: pass

    def __exit__(self, *a):
        pass


def s_with_enter():
    with Ctx():
        pass


def sub_gen():
    end = gt('yield_from')
    while clk() < end: pass
    yield 1


def deleg_gen():
    yield from sub_gen()


def s_yield_from():
    for _ in deleg_gen():
        pass


def partial_target(a):
    end = gt('partial')
    while clk() < end: pass


def s_partial():
    functools.partial(partial_target, 1)()


N_LISTCOMP = 1


def calibrate():
    global N_LISTCOMP
    n = 100000
    while True:
        t = clk()
        [x for x in range(n) if x * x % 7 == 3]
        dt = clk() - t
        if dt > 0.05:
            N_LISTCOMP = int(n * DUR / dt)
            return
        n *= 2


NO_WARMUP = {'s_module', 's_listcomp'}
SCENARIOS = [k for k in list(globals()) if k.startswith('s_')]


def main():
    out = sys.argv[1]
    names = sys.argv[2:] or SCENARIOS
    trace = os.environ.get('GT_TRACE', '')
    if trace == 'monitoring':
        # C callback (slice) so no tracer Python frames appear; bytecode becomes INSTRUMENTED_*.
        m = sys.monitoring; E = m.events
        m.use_tool_id(3, 'gt')
        for ev in (E.LINE, E.INSTRUCTION, E.PY_START, E.JUMP):
            if ev:
                m.register_callback(3, ev, slice)
        m.set_events(3, E.LINE | E.INSTRUCTION | E.PY_START | E.JUMP)
    elif trace == 'setprofile':
        sys.setprofile(slice)
    calibrate()
    pyroenv.start()
    import gtlib
    for name in names:
        fn = globals()[name if name.startswith('s_') else 's_' + name]
        if name not in NO_WARMUP:
            gtlib.WARMUP = True
            for _ in range(int(os.environ.get('GT_WARMUP', '4'))):
                fn()
            gtlib.WARMUP = False
        fn()
        for label in list(__import__('gtlib').CPU):
            if __import__('gtlib').CPU[label][1] is None:
                done(label)
    pyroenv.stop()
    dump(out)


if __name__ == '__main__':
    if os.environ.get('GT_THREAD'):
        import threading
        t = threading.Thread(target=main, name='gt-worker')
        t.start()
        t.join()
    else:
        main()
