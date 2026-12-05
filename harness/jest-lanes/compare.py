"""compare.py REF.json OTHER.json [OTHER.json...] : test-by-test differences between Jest JSON reports.

A test is keyed by (file relative to the repo root, ancestorTitles + title). Prints, for each OTHER: tests whose
status differs, tests missing on either side, and the counts. Files that failed to run (no assertion results) count
each as one entry '<file did not run>'.
"""
import json
import sys


def load(p):
    r = json.load(open(p))
    out = {}
    for t in r['testResults']:
        f = t['name'].split('/backenly/', 1)[-1]
        if not t['assertionResults']:
            out[(f, '<file>')] = t['status']
        for a in t['assertionResults']:
            out[(f, ' > '.join(a['ancestorTitles'] + [a['title']]))] = a['status']
    return out


ref = load(sys.argv[1])
print(f'{sys.argv[1]}: {len(ref)} tests; ' + ', '.join(f'{s}={sum(1 for v in ref.values() if v == s)}' for s in sorted(set(ref.values()))))
for p in sys.argv[2:]:
    o = load(p)
    diff = sorted(k for k in set(ref) & set(o) if ref[k] != o[k])
    miss = sorted(set(ref) - set(o))
    extra = sorted(set(o) - set(ref))
    print(f'{p}: {len(o)} tests; differences {len(diff)}, missing {len(miss)}, extra {len(extra)}')
    for k in diff[:40]:
        print(f'  DIFF {k[0]} :: {k[1]}: {ref[k]} -> {o[k]}')
    for k in miss[:10]:
        print(f'  MISSING {k[0]} :: {k[1]}')
    for k in extra[:10]:
        print(f'  EXTRA {k[0]} :: {k[1]}')
