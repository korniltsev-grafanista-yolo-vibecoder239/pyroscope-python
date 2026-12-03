import os, sys, time, subprocess
MODE = sys.argv[1]; DUR = float(os.environ.get('WL_DUR', '4'))
pk = '/tmp/site2'
if not os.path.exists(pk):
    subprocess.run([sys.executable, '-m', 'pip', 'install', '-q', '--no-index', '--find-links', '/pkgs', '--target', pk,
                    'jinja2', 'pydantic', 'attrs', 'uvloop'], check=True, stderr=subprocess.DEVNULL)
sys.path.insert(1, pk)
import pyroenv

def loop(fn):
    t = time.process_time() + DUR
    while time.process_time() < t:
        fn()

def w_jinja():
    import jinja2
    env = jinja2.Environment()
    def myfilt(x):
        s = 0
        for k in range(200): s += k * x
        return s
    env.filters['myfilt'] = myfilt
    tpl = env.from_string('{% for i in items %}{{ i|myfilt }},{% endfor %}')
    items = list(range(50))
    loop(lambda: tpl.render(items=items))

def w_pydantic():
    from pydantic import BaseModel, field_validator
    class M(BaseModel):
        a: int
        b: str
        @field_validator('a')
        @classmethod
        def check_a(cls, v):
            s = 0
            for k in range(300): s += k
            return v
    def go():
        for i in range(50): M(a=i, b='x')
    loop(go)

def w_dataclass():
    import dataclasses, attrs
    @dataclasses.dataclass
    class D:
        a: int; b: int; c: int = 3
        def __post_init__(self):
            s = 0
            for k in range(100): s += k
    @attrs.define
    class A:
        a: int; b: int
    def go():
        for i in range(200): D(1, 2); A(1, 2)
    loop(go)

def w_json():
    import json
    def hook(d):
        s = 0
        for k in range(100): s += k
        return d
    data = json.dumps([{'a': i, 'b': [1, 2]} for i in range(200)])
    def dflt(o):
        s = 0
        for k in range(100): s += k
        return 1
    objs = [object() for _ in range(200)]
    def go():
        json.loads(data, object_hook=hook); json.dumps(objs, default=dflt)
    loop(go)

def w_re():
    import re
    r = re.compile(r'\w+')
    text = 'hello world foo bar ' * 100
    def repl(m):
        s = 0
        for k in range(100): s += k
        return 'x'
    loop(lambda: r.sub(repl, text))

def w_uvloop():
    import asyncio, uvloop
    async def work():
        s = 0
        for k in range(2000): s += k
    async def main():
        t = time.process_time() + DUR
        while time.process_time() < t:
            await asyncio.gather(*[work() for _ in range(20)])
    uvloop.run(main())

def w_cache():
    import functools
    class C:
        @functools.cached_property
        def prop(self):
            s = 0
            for k in range(200): s += k
            return s
    @functools.lru_cache(maxsize=1)
    def f(x):
        s = 0
        for k in range(200): s += k
        return s
    def go():
        for i in range(100): C().prop; f(i)
    loop(go)

def w_http():
    import threading, http.server, urllib.request
    class H(http.server.BaseHTTPRequestHandler):
        def do_GET(self):
            s = 0
            for k in range(20000): s += k
            b = b'ok'; self.send_response(200); self.send_header('Content-Length', '2'); self.end_headers(); self.wfile.write(b)
        def log_message(self, *a): pass
    srv = http.server.ThreadingHTTPServer(('127.0.0.1', 0), H)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    url = 'http://127.0.0.1:%d/' % srv.server_address[1]
    t = time.time() + DUR * 1.5
    while time.time() < t:
        urllib.request.urlopen(url).read()
    srv.shutdown()

def w_native():
    import threading, zlib, hashlib
    data = os.urandom(1 << 20)
    def zl():
        t = time.thread_time() + DUR
        while time.thread_time() < t:
            zlib.compress(data, 6)
    def hs():
        t = time.thread_time() + DUR
        while time.thread_time() < t:
            hashlib.sha256(data).digest()
    th = [threading.Thread(target=f) for f in (zl, zl, hs, hs)]
    for x in th: x.start()
    def py():
        s = 0
        for k in range(1000): s += k
    loop(py)
    for x in th: x.join()

def burn(n):
    s = 0
    for k in range(n): s += k
    return s

class K:
    def __init__(self, v): self.v = v
    def __hash__(self):
        burn(50)
        return hash(self.v)
    def __eq__(self, o):
        return self.v == o.v
    def __lt__(self, o):
        burn(50)
        return self.v < o.v
    def __reduce__(self):
        burn(50)
        return (K, (self.v,))

def gen(n):
    for i in range(n):
        burn(50)
        yield i

def w_builtins():
    import pickle, random
    ks = [K(i) for i in range(200)]
    random.shuffle(ks)
    def go():
        d = {k: 1 for k in ks}
        sorted(ks)
        pickle.dumps(ks)
        sum(gen(200))
    loop(go)

def tiny(x):
    return x

def w_entry():
    r = range(10000)
    def go():
        for _ in map(tiny, r):
            pass
    loop(go)

def w_pycall():
    def go():
        for x in range(10000):
            tiny(x)
    loop(go)

def w_webapp():
    import concurrent.futures, json, jinja2
    from pydantic import BaseModel, field_validator
    class Item(BaseModel):
        id: int
        name: str
        @field_validator('name')
        @classmethod
        def chk(cls, v):
            burn(30)
            return v
    env = jinja2.Environment()
    tpl = env.from_string('<ul>{% for i in items %}<li>{{ i.name|upper }}</li>{% endfor %}</ul>')
    def handle(n):
        items = [Item(id=i, name='n%d' % i) for i in range(40)]
        html = tpl.render(items=items)
        return len(json.dumps([it.model_dump() for it in items])) + len(html)
    t = time.process_time() + DUR
    with concurrent.futures.ThreadPoolExecutor(4) as ex:
        while time.process_time() < t:
            list(ex.map(handle, range(32)))

def w_imports():
    import pydantic, jinja2, attrs, asyncio, email.mime.multipart, http.server, decimal, xml.dom.minidom, logging.handlers, unittest, argparse, pydoc
    from pydantic import BaseModel
    class M(BaseModel):
        a: int

def w_aio():
    import asyncio
    async def inner():
        burn(300)
        await asyncio.sleep(0)
    async def mid():
        async for _ in agen():
            await inner()
    async def agen():
        for i in range(3):
            yield i
    async def outer():
        t = time.process_time() + DUR
        while time.process_time() < t:
            await asyncio.gather(*[mid() for _ in range(10)])
    asyncio.run(outer())

class Node:
    def __init__(self, child): self.child = child
    def __repr__(self):
        if self.child is None:
            burn(20000)
            return 'leaf'
        return 'N(' + repr(self.child) + ')'

def w_deeprepr():
    depth = int(os.environ.get('DEPTH', '140'))
    n = None
    for _ in range(depth): n = Node(n)
    loop(lambda: repr(n))

def w_cfgthread():
    pass

if MODE == 'cfgthread':
    import threading
    def worker():
        t = time.thread_time() + DUR
        while time.thread_time() < t:
            burn(1000)
    w = threading.Thread(target=worker, name='early'); w.start()
    c = threading.Thread(target=pyroenv.start, name='cfg'); c.start(); c.join()
    t = time.thread_time() + DUR
    while time.thread_time() < t:
        tiny(burn(1000))
    w.join()
    pyroenv.stop()
else:
    pyroenv.start()
    globals()['w_' + MODE]()
    pyroenv.stop()
