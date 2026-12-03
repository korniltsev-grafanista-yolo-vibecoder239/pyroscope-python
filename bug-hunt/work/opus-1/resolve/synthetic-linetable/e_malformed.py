"""(e) malformed co_linetable (CPython does not validate it): garbage bytes, truncated long entry, table ending
before the hot loop, 1 MiB+ table. The profile must keep the stack (line 0/-1 or some line) and not crash."""
import sys, time, types, pyroenv
clk = time.thread_time
PY311 = sys.version_info >= (3, 11)
def hot(dur):
    end = clk() + dur
    while clk() < end: pass
co = hot.__code__
variants = {
    'garbage': bytes(range(256)) * 2,
    'truncated': bytes([0x80 | (14 << 3) | 0, 0x41]) if PY311 else bytes([2]),
    'short_table': co.co_linetable[:2],
    'huge_table': (bytes([0x80 | (13 << 3) | 0, 0]) * (600 * 1024)) if PY311 else bytes([0, 0]) * (600 * 1024) + co.co_linetable,
}
fns = {}
for k, tab in variants.items():
    kw = dict(co_linetable=tab, co_name='hot_' + k)
    if PY311: kw['co_qualname'] = 'hot_' + k
    fns[k] = types.FunctionType(co.replace(**kw), globals())
pyroenv.start()
for k in variants:
    fns[k](0.7)
pyroenv.stop()
print('survived')
