# mksyn.py SRC_LANES DST_LANES K : a synthetic trace for the E3 memory bar: SRC's trace.out with every P and Q line
# written K times in place (same time, same process: the hold windows and the job tree are unchanged); every other file
# of the lanes directory is linked from SRC.
import os, sys
src, dst, k = sys.argv[1], sys.argv[2], int(sys.argv[3])
os.makedirs(dst, exist_ok=True)
for n in os.listdir(src):
    if n != 'trace.out' and not os.path.exists(dst + '/' + n): os.symlink(src + '/' + n, dst + '/' + n)
with open(src + '/trace.out', 'rb') as f, open(dst + '/trace.out', 'wb') as o:
    for line in f:
        o.write(line * k if line[:2] in (b'P ', b'Q ') else line)
