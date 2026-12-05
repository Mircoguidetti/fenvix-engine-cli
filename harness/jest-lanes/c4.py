"""Block J, J-9 (Amendment 5): C4 on the job-to-server side of each pooled connection.

c4.py RUN_DIR RUN_DIR [RUN_DIR...] [--json OUT]

Each RUN_DIR holds a holds.jsonl written with PROXY_C2S=1 (proxy.py: per connection and hold interval, the sha256 of
the ordered statement texts the job sent -- Query texts, and the prepared statement's text at every Bind --
parameters left out, and their count). Per file, the intervals of its S, R and E holds (the S hold closes the gap
before the file, M0 R10-1), each connection's statement sequence in the order connections first appear. A file PASSES
C4 when that list is equal in every run; a file whose list differs -- another split of its queries over the pooled
connections, another order, another statement -- FAILS and takes the serial path. A connection whose stream could not
be parsed (count -1) fails its file. Byte content (the server side) is not judged here (the boundary rule's).
"""
import collections
import hashlib
import json
import sys

args = [a for a in sys.argv[1:] if not a.startswith('--')]
if '--json' in sys.argv:
    out_json = sys.argv[sys.argv.index('--json') + 1]
    args = [a for a in args if a != out_json]
else:
    out_json = None


def per_file(d):
    seqs = collections.defaultdict(lambda: collections.OrderedDict())   # file -> conn -> [hash per interval]
    bad = set()
    for l in open(d + '/holds.jsonl'):
        r = json.loads(l)
        if r.get('kind') not in ('S', 'R', 'E'):
            continue
        for c in r.get('proxy') or []:
            if len(c) < 7:
                bad.add(r['key'])
                continue
            if c[6] == -1:
                bad.add(r['key'])
            if c[6]:
                seqs[r['key']].setdefault(c[0], []).append((c[5], c[6]))
    # connection identity across runs is meaningless: the list of per-connection sequences in first-use order
    return {f: [hashlib.sha256(json.dumps(v).encode()).hexdigest()[:16] for v in conns.values()] for f, conns in seqs.items()}, bad


runs = [per_file(d) for d in args]
files = sorted(set().union(*[set(r[0]) for r in runs]))
passed, failed = [], []
for f in files:
    lists = [r[0].get(f, []) for r in runs]
    if any(f in r[1] for r in runs) or any(x != lists[0] for x in lists[1:]):
        failed.append(f)
    else:
        passed.append(f)
print('C4 (statement sequences per pooled connection, %d runs): files with statements %d; PASS %d; FAIL %d' % (len(runs), len(files), len(passed), len(failed)))
why = collections.Counter()
for f in failed:
    lists = [r[0].get(f, []) for r in runs]
    if any(f in r[1] for r in runs):
        why['unparsed stream'] += 1
    elif len({len(x) for x in lists}) > 1:
        why['another number of connections'] += 1
    elif all(sorted(x) == sorted(lists[0]) for x in lists):
        why['same sequences, other connection order'] += 1
    else:
        why['another split or other statements'] += 1
print('FAIL by shape:', dict(why))
if out_json:
    json.dump({'pass': passed, 'fail': failed}, open(out_json, 'w'), indent=1)
