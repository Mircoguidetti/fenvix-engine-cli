# pathstats.py RUN_REC : over RUN_REC/trace.out.gz, read with tracefile.read: records, not-whole reasons, cut fields,
# the longest P/Q path in bytes, and how many P/Q paths are 199 bytes or longer (read whole only through pieces).
import gzip, os, shutil, sys, tempfile
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '../..')); import tracefile
rec = sys.argv[1]; t = tempfile.mkdtemp()
with gzip.open(rec + '/trace.out.gz') as f, open(t + '/trace.out', 'wb') as o: shutil.copyfileobj(f, o)
for x in ('pieces.txt',):
    if os.path.exists(rec + '/' + x): shutil.copy(rec + '/' + x, t)
ns = set()
for line in open(t + '/trace.out', 'rb'):
    f = line.split(b' ', 3)
    if line[:1] in b'PE' and len(f) > 2: ns.add(f[2].decode())
r, bad, cut = tracefile.read(t + '/trace.out', ns)
L = [len(x[2][0].encode()) for x in r if x[1][0] in ('P', 'Q') and x[2]]
print('records %d | not whole %d %s | cut fields %d | longest P/Q path %d bytes | P/Q paths >= 199 bytes %d' % (len(r), len(bad), bad[:1], len(cut), max(L), sum(1 for x in L if x >= 199)))
shutil.rmtree(t)
