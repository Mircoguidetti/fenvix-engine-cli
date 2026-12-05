# O1 (reset-hold review): an unlogged relation at the hold must make the boundary not held.
# boundary.judge parses "unlogged <db> <rel>" with split(' ') and len == 3, so a relation name with a space is skipped.
import sys, os
sys.path.insert(0, sys.argv[1]); import boundary
fp = open(os.path.join(os.path.dirname(__file__), 'fp-b.txt')).read()
B = [[0, 'h', 0, 'd']]
held, why = boundary.judge(fp, fp, B, B, [])
print('fingerprint has unlogged line:', [l for l in fp.splitlines() if l.startswith('unlogged')])
print('held =', held, '| why =', repr(why))
# control: the same with a name without a space
fp2 = fp.replace('public.my tbl', 'public.mytbl')
print('control (no space): held =', boundary.judge(fp2, fp2, B, B, [])[0])
assert not held, 'FAIL: boundary HELD with an unlogged relation present (O1 false green)'
