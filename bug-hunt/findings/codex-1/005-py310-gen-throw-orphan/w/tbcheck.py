import sys, traceback
seen = []
def inner():
    while True:
        try:
            yield
        except ValueError:
            seen.append([f.name for f in traceback.extract_stack()])
def middle():
    yield from inner()
def outer():
    yield from middle()
def run():
    g = outer(); next(g); g.throw(ValueError)
run()
print(sys.version.split()[0], 'stack seen inside inner during throw():', ' ; '.join(seen[0]))
