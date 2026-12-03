# chain.py D IDS... : PSR's file list for the prototype: the given files plus, closed, every earlier file (serial order)
# whose writes (analysis.json is not enough: re-derived from the lane records by analyze7fp) ... simplified: the
# prototype has no per-file write list in analysis.json, so the chain is every file from the first given file on,
# in serial order (a superset of the M0 chain: it can only cost speed).
import json, sys
D, ids = sys.argv[1], sys.argv[2:]
order = json.load(open(D + '/plan.json'))['order'].split()
first = min(order.index(i) for i in ids)
print(' '.join(order[first:]))
