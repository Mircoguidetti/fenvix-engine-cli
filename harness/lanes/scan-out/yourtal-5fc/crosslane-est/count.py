import re, sys
L = [l for l in open(sys.argv[1]) if re.match(r'(O?F\d+) lane 2 ', l)]
un = [l for l in L if '-> UNPROVEN' in l]
cross = [l for l in un if all(re.search(r'wrote .*\(looked up as ', x) for x in l.split('-> UNPROVEN: ', 1)[1].strip().split(' | '))]
anyw = sum(1 for l in un if 'looked up as any' in l)
print('%-4s lane-2 files %d, UNPROVEN %d (with an "as any" reason %d; only cross-lane reasons %d)' % (sys.argv[2], len(L), len(un), anyw, len(cross)))
