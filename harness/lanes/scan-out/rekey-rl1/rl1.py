# rl1.py REC SIDE : RL1 row-level read-set on rekey 1/4 (coordinator 05:05). REC = run/scan/rec, SIDE = 1 (serial A) or 2.
# Statements: the lane Postgres's log (log_statement=all, prefix '%m_[%p]_', bind parameters in DETAIL); file windows from
# holdtimes (file k = from 'ack' of the previous main hold to 'arr Fk'). F16's owners: tenant_id, application_id, actor_id,
# subject_end_user_id of every security_events row inserted in F16's window. A statement on security_events in a window
# k >= 17 is CLEARED only if its WHERE is a conjunction (no OR) holding an equality or IN on an owner column whose bound
# values are all outside F16's owners; a plain INSERT ... VALUES reads no row and is listed apart; everything else READS.
import re, sys, json, datetime, collections
REC, SIDE = sys.argv[1], sys.argv[2]; R = f'{REC}/{SIDE}'; W = int(sys.argv[3]) if len(sys.argv) > 3 else 16   # the writer file (default F16)
keys = json.load(open(REC + '/keys.json')); inv = {v: k.split('/apps/api/')[-1] for k, v in keys.items()}
ht = [l.split() for l in open(R + '/holdtimes')]
win = []; prev = None
for a, k, t in ht:
    t = int(t)
    if a == 'ack': prev = t
    if a == 'arr' and k.startswith('F'): win.append((int(k[1:]), prev, t))
def fileof(ns):
    for k, a, b in win:
        if a is not None and a <= ns <= b: return k
    return None
LINE = re.compile(r'^(\d{4}-\d\d-\d\d \d\d:\d\d:\d\d\.\d{3}) UTC_\[(\d+)\]_(\w+):  (.*)$')
stm = []; cur = None
for l in open(R + '/pg.log', errors='replace'):
    m = LINE.match(l.rstrip('\n'))
    if m:
        ts, pid, lvl, msg = m.groups()
        if lvl == 'LOG' and (msg.startswith('statement: ') or msg.startswith('execute ')):
            ns = int(datetime.datetime.strptime(ts, '%Y-%m-%d %H:%M:%S.%f').replace(tzinfo=datetime.timezone.utc).timestamp() * 1e9)
            cur = {'ns': ns, 'pid': pid, 'sql': msg.split(': ', 1)[1], 'params': {}}; stm.append(cur)
        elif lvl == 'DETAIL' and msg.startswith('parameters: ') and cur is not None:
            for pm in re.finditer(r"\$(\d+) = (NULL|'((?:[^']|'')*)')", msg): cur['params'][int(pm.group(1))] = None if pm.group(2) == 'NULL' else pm.group(3).replace("''", "'")
        else: cur = None if lvl != 'DETAIL' else cur
    elif cur is not None and not l.startswith('20'):
        cur['sql'] += '\n' + l.rstrip('\n')
SE = [s for s in stm if 'security_events' in s['sql'] and 'string_agg' not in s['sql'] and 'pg_class' not in s['sql']]
for s in SE: s['k'] = fileof(s['ns'])
OWN = ('tenant_id', 'application_id', 'actor_id', 'subject_end_user_id')
ins_cols = lambda s: [c.strip('" ') for c in re.search(r'\(([^)]*)\)\s*VALUES', s['sql']).group(1).split(',')]
f16 = collections.defaultdict(set)
for s in SE:
    if s['k'] == W and s['sql'].lstrip().upper().startswith('INSERT'):
        cols = ins_cols(s)
        for i, c in enumerate(cols):
            if c in OWN and s['params'].get(i + 1): f16[c].add(s['params'][i + 1])
allf16 = set().union(*f16.values()) if f16 else set()
def classify(s):
    q = s['sql']; u = q.lstrip().upper()
    if u.startswith('INSERT') and ' SELECT ' not in u and 'ON CONFLICT' not in u: return 'INSERT-VALUES', ''
    w = re.search(r'\bWHERE\b(.*?)(\bORDER BY\b|\bLIMIT\b|\bGROUP BY\b|\bRETURNING\b|\bOFFSET\b|$)', q, re.S | re.I)
    if not w: return 'READS', 'no WHERE'
    cond = w.group(1)
    if re.search(r'\bOR\b', cond, re.I): return 'READS', 'OR in WHERE'
    if re.search(r'\bJOIN\b', q, re.I) and 'security_events' not in q.split('JOIN', 1)[0]: return 'READS', 'join'
    for c in OWN:
        m = re.search(r'"?%s"?\s*=\s*\$(\d+)' % c, cond)
        if m:
            v = s['params'].get(int(m.group(1)))
            if v is not None and v not in allf16: return 'CLEARED', f'{c} = bound value outside the writer'
            if v in allf16: return 'READS', f'{c} = a writer owner value'
        m = re.search(r'"?%s"?\s*IN\s*\(([^)]*)\)' % c, cond)
        if m:
            vs = [s['params'].get(int(x)) for x in re.findall(r'\$(\d+)', m.group(1))]
            if vs and all(v is not None and v not in allf16 for v in vs): return 'CLEARED', f'{c} IN bound values outside F16'
    return 'READS', 'no owner equality'
out = collections.defaultdict(list)
for s in SE:
    if s['k'] is None or s['k'] <= W: continue
    c, why = classify(s); s['cls'] = c; s['why'] = why; out[s['k']].append(s)
print('side', SIDE, 'statements on security_events', len(SE), '| writer inserts', sum(1 for s in SE if s['k'] == W and s['sql'].lstrip().upper().startswith('INSERT')),
      '| writer owners', {c: len(v) for c, v in f16.items()})
reads_files = sorted(k for k, L in out.items() if any(s['cls'] == 'READS' for s in L))
print('files after the writer with a statement on security_events:', len(out), '| READS the writer rows:', reads_files)
kinds = collections.Counter((s['cls'], s['why']) for L in out.values() for s in L); print('by class:', dict(kinds))
seen = set()
for k in reads_files:
    for s in out[k]:
        if s['cls'] != 'READS': continue
        sig = (k, re.sub(r'\s+', ' ', s['sql'])[:160])
        if sig in seen: continue
        seen.add(sig); print(f'  F{k} {inv.get("F%d" % k, "?")} | {s["why"]} | {sig[1]}')
json.dump({'reads_files': reads_files, 'f16_owners': {c: sorted(v) for c, v in f16.items()}, 'windows': win}, open(f'/home/user/fenvix-engine-cli/harness/lanes/scan-out/rekey-rl1/rl1-side{SIDE}-W{W}.json', 'w'))
