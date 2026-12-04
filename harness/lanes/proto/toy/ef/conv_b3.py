# conv_b3.py DIR : rewrites the reviewer's piece records (mkef.py: "K <t> <ns> <tid> <i>", i = 1 for the second piece)
# into the engine's format B3 ("K <t> <ns> <tid> <field> <i>", the record's own field is piece 1, so i + 1). The
# reviewer's pieces all continue a P path (utf8, inter), so the field is P. Nothing else in trace.out changes.
import sys
p = sys.argv[1] + '/trace.out'
out = []
for line in open(p, 'rb').read().split(b'\n'):
    if line.startswith(b'K '):
        head, sep, piece = line.partition(b'\x1f')
        f = head.split(b' ')
        assert len(f) == 5, line[:60]
        line = b' '.join(f[:4] + [b'P', b'%d' % (int(f[4]) + 1)]) + sep + piece
    out.append(line)
open(p, 'wb').write(b'\n'.join(out))
