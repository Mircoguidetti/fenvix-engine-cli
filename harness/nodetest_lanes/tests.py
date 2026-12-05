# tests.py : per-test results of fenvix-app's test steps (measurement glue, block H prototype).
#   tests.py nt JSONL CWD                  -> JSON {file: {test id: status}} from the light-measure reporter's lines
#   tests.py vitest JSONL CWD OUT          -> the same as a Vitest-shaped results.json (testResults[].name = absolute
#                                             path, assertionResults[].fullName/status), what M0's judge reads
#   tests.py rls LOG                       -> JSON {"supabase/tests/run-local.sh": {check: status}} from the script's output
# Test ids and statuses follow light-measure's node_test.py parse_events (A2 point 1): a test is
# "<file>:<line>:<column>:<name>#<n>" (n: repeat count of that key), suites are not tests, a skip/todo pass is
# "skipped", a failing todo is "skipped"; a file-level failure is the test "(file error)".
import json, os, sys

def events(p):
    out = []
    try:
        for line in open(p):
            line = line.strip()
            if line:
                try: out.append(json.loads(line))
                except ValueError: pass
    except OSError: pass
    return out

def nt(p, cwd):
    ev = events(p)
    for e in ev:
        if e.get('ev') == 'reporter:start': cwd = e.get('cwd') or cwd
    rel = lambda f: os.path.relpath(f, cwd) if f and os.path.isabs(f) else (f or '?')
    files, seen = {}, {}
    for e in ev:
        k = e.get('ev')
        if k not in ('test:pass', 'test:fail'): continue
        if e.get('nesting', 0) == 0 and 'name' in e and e.get('file') and os.path.normpath(os.path.join(cwd, e['name'])) == os.path.normpath(e['file']):
            if k == 'test:fail': files.setdefault(rel(e['file']), {})['(file error)'] = 'failed'
            else: files.setdefault(rel(e['file']), {})
            continue
        if e.get('type') == 'suite': continue
        key = (rel(e.get('file')), e.get('line'), e.get('column'), e.get('name'))
        n = seen.get(key, 0); seen[key] = n + 1
        tid = '%s:%s:%s:%s#%d' % (key[0], key[1], key[2], key[3], n)
        st = ('skipped' if (e.get('skip') or e.get('todo')) else 'passed') if k == 'test:pass' else ('skipped' if e.get('todo') else 'failed')
        files.setdefault(key[0], {})[tid] = st
    return files

CHECKS = ['API RLS OK', 'CI RLS OK', 'CI EXPLORE RLS OK', 'GH RLS OK', 'WARM RLS OK', 'RUNNERS CHECK OK', 'RUN PROOF CHECK OK',
          'SIDE BY SIDE CHECK OK', 'REMOVE DELETE RLS OK', 'SIDE BY SIDE ROLLBACK OK']
def rls(p):
    try: lines = [l.strip() for l in open(p, errors='replace')]
    except OSError: lines = []
    t = {c: ('passed' if c in lines else 'failed') for c in CHECKS}
    t['done line'] = 'passed' if any(l.startswith('done: migrations') for l in lines) else 'failed'
    return {'supabase/tests/run-local.sh': t}

if __name__ == '__main__':
    m = sys.argv[1]
    if m == 'nt': print(json.dumps(nt(sys.argv[2], sys.argv[3]), indent=0, sort_keys=True))
    elif m == 'rls': print(json.dumps(rls(sys.argv[2]), indent=0, sort_keys=True))
    elif m == 'vitest':
        cwd = sys.argv[3]; fs = nt(sys.argv[2], cwd); res = []
        for f, ts in sorted(fs.items()):
            res.append({'name': os.path.normpath(os.path.join(cwd, f)), 'status': 'failed' if 'failed' in ts.values() else 'passed',
                        'assertionResults': [{'fullName': t, 'status': s} for t, s in sorted(ts.items()) if t != '(file error)']})
        json.dump({'testResults': res}, open(sys.argv[4], 'w'))
