# tm.py OUT_TOP SCRIPT ARGS... : runs SCRIPT as __main__ under tracemalloc; writes the peak and the top 20 allocation
# sites (by line, at the peak) to OUT_TOP. stdout/stderr of the script pass through.
import runpy, sys, tracemalloc, atexit
top, script = sys.argv[1], sys.argv[2]; sys.argv = sys.argv[2:]
tracemalloc.start(1)
snap = {}
def done():
    cur, peak = tracemalloc.get_traced_memory()
    s = tracemalloc.take_snapshot()
    with open(top, 'w') as f:
        f.write('traced at exit %.1f MiB, peak %.1f MiB\n' % (cur / 2**20, peak / 2**20))
        for st in s.statistics('lineno')[:20]: f.write('%s\n' % st)
atexit.register(done)
runpy.run_path(script, run_name='__main__')
