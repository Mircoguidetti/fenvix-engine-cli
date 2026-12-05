# NF-2 / R5: a relation name holding U+2028 passes svcfp's control-byte check, then svcfp crashes in its own pg_class
# parse (str.splitlines splits on U+2028). The output stops after the databases already printed; the judge compares the
# canon lines present and holds the boundary; decide_m's NF-2 scan looks only for "svcfp fail-closed:".
import sys, os, glob
sys.path.insert(0, sys.argv[1]); import boundary
here = os.path.dirname(os.path.abspath(__file__))
a, b = open(here + '/rfp-lane.txt').read(), open(here + '/rfp-verif.txt').read()
B = [[0, 'h', 0, 'd']]
held, why = boundary.judge(a, b, B, B, [])
print('svcfp fail-closed line present:', any(x.startswith('svcfp fail-closed: ') for x in a.splitlines()))
print('canon lines compared:', [x for x in a.splitlines() if x.startswith('canon ')])
print('held =', held, '| why =', repr(why))
assert not held, 'FAIL: boundary HELD although svcfp crashed before fingerprinting app5, whose table differs (false green)'
