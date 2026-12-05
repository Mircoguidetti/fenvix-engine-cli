"""Block J, J-6: C0 by class, on a lane's strace record (lane.sh: connect and bind, -f, -ttt, exits) and its hold
record (holds.jsonl: S and E per file). M0's bind-in-window rule (analyze_m.py R7-1/R8-1/R9-2), applied per file.

c0.py NET_TRACE HOLDS_JSONL [--json OUT]

Per file window [S, E], and every connect made in it -- or in the gap before it (M0 R10-1: the gap after a file is a
lookup of the next file) -- by any process of the job:
  db        127.0.0.1:5432, the lane's proxied database port                         -> C0 holds (Amendment 1)
  redis     127.0.0.1:6379, the lane's own Redis                                      -> a lane service, not a door
  own       a loopback port, or a unix socket path, that a process of the job BOUND (return 0) inside this same
            window -- exactly, or with port 0 when the connected port is in the ephemeral range -- and that was NOT
            listening in the lane's socket table at the file's S hold (M0 R8-1: an endpoint already there when the file
            started is a leftover of something earlier, so a door). No socket table at the hold: door.
  lookup    AF_UNIX connect that returned ENOENT (M0 M3a: a path lookup, nothing answered)
  door      everything else: a loopback endpoint the file did not bind in its window (a leftover of an earlier file
            included), DNS (:53), any non-loopback address, /var/run/docker.sock, a unix socket not bound in the window
A file with a door takes the serial path (whole file); the reasons are printed.
"""
import bisect
import collections
import json
import re
import sys

NET, HOLDS = sys.argv[1], sys.argv[2]
try:
    lo, hi = (int(x) for x in open('/proc/sys/net/ipv4/ip_local_port_range').read().split())
except OSError:
    lo, hi = 32768, 60999

# file windows, with the socket table at each S hold
S, SS, win, table = {}, {}, [], []
for l in open(HOLDS):
    r = json.loads(l)
    if r['kind'] == 'S':
        S[r['key']] = r['t'] / 1e9
        SS[r['key']] = r.get('ss')
    elif r['kind'] == 'E' and r['key'] in S:
        win.append((S.pop(r['key']), r['t'] / 1e9, r['key'], SS.pop(r['key'], None)))
win.sort(key=lambda w: w[0])
starts = [w[0] for w in win]


def window_of(t, gap_to_next=True):
    i = bisect.bisect_right(starts, t) - 1
    if i >= 0 and win[i][0] <= t <= win[i][1]:
        return i
    if gap_to_next and i + 1 < len(win):
        return i + 1   # in the gap before the next file: that file's (R10-1)
    return None


EP = re.compile(r'\{sa_family=(AF_INET6?|AF_UNIX)(?:, sun_path=(?:@)?"([^"]*)"|, sin6?_port=htons\((\d+)\)(?:, sin6_flowinfo=[^,]*)?, (?:sin_addr=inet_addr\("([^"]+)"\)|inet_pton\(AF_INET6, "([^"]+)"\)))?')
binds = []                         # (t, pid, win, ep)
alive_until = {}                   # pid -> exit time
events = []                        # (t, pid, call, ep, result)
pending = {}                       # pid -> (t, call, ep) for <unfinished ...>
for l in open(NET, errors='replace'):
    p = l.split(None, 2)
    if len(p) < 3:
        continue
    pid, t, rest = p[0], float(p[1]), p[2]
    if rest.startswith('+++ exited') or rest.startswith('+++ killed'):
        alive_until[pid] = t
        continue
    m = re.match(r'(connect|bind)\((\d+), (.*)', rest)
    if m:
        call = m.group(1)
        e = EP.search(m.group(3))
        ep = None
        if e:
            fam, path, port, a4, a6 = e.groups()
            ep = ('unix', path) if fam == 'AF_UNIX' else ('inet', a4 or a6, int(port))
        if '<unfinished ...>' in rest:
            pending[pid] = (t, call, ep)
            continue
        res = rest.rsplit('= ', 1)[-1].strip() if '= ' in rest else '?'
        events.append((t, pid, call, ep, res))
        continue
    m = re.match(r'<\.\.\. (connect|bind) resumed>.*= (.*)$', rest)
    if m and pid in pending:
        t0, call, ep = pending.pop(pid)
        events.append((t0, pid, call, ep, m.group(2).strip()))

for t, pid, call, ep, res in events:
    if call == 'bind' and ep and res.startswith('0'):
        binds.append((t, pid, window_of(t, gap_to_next=False), ep))


def matches(bep, cep):
    if bep[0] != cep[0]:
        return False
    if bep[0] == 'unix':
        return bep[1] == cep[1]
    return bep[2] == cep[2] or (bep[2] == 0 and lo <= cep[2] <= hi)


per = collections.defaultdict(collections.Counter)
why = collections.defaultdict(list)
for t, pid, call, ep, res in events:
    if call != 'connect' or ep is None:
        continue
    w = window_of(t)
    if w is None:
        continue
    key = win[w][2]
    if ep[0] == 'unix':
        if 'ENOENT' in res:
            per[key]['lookup'] += 1
            continue
        if ep[1] == '/var/run/docker.sock':
            per[key]['door'] += 1
            why[key].append('docker.sock')
            continue
    else:
        addr, port = ep[1], ep[2]
        loop = addr.startswith('127.') or addr in ('::1', '::ffff:127.0.0.1')
        if loop and port == 5432:
            per[key]['db'] += 1
            continue
        if loop and port == 6379:
            per[key]['redis'] += 1
            continue
        if port == 53 or not loop:
            per[key]['door'] += 1
            why[key].append('%s %s:%d' % ('DNS' if port == 53 else 'network', addr, port))
            continue
    mine = [b for b in binds if b[2] == w and b[0] <= t and matches(b[3], ep)]
    tab = win[w][3]
    if tab is None:
        leftover = True
    elif ep[0] == 'unix':
        leftover = ep[1] in tab['unix'] or ('@' + ep[1]) in tab['unix']
    else:
        leftover = ep[2] in tab['tcp']
    if mine and not leftover:
        per[key]['own'] += 1
    else:
        per[key]['door'] += 1
        label = ep[1] if ep[0] == 'unix' else '%s:%d' % (ep[1], ep[2])
        why[key].append('%s %s' % (label, ('listening before the file started (a leftover)' if tab is not None else 'no socket table at the hold') if leftover else 'not bound in this window'))

doors = sorted(k for k in per if per[k]['door'])
print('files with a window: %d; files with a door (serial path): %d' % (len(win), len(doors)))
kinds = collections.Counter()
for k in doors:
    ks = {re.sub(r':\d+.*', '', w.split(' ')[0]) if not w.startswith(('DNS', 'network', 'docker')) else w.split(' ')[0] for w in why[k]}
    for x in ks:
        kinds[x] += 1
print('door kinds (files):', dict(kinds))
for k in doors:
    print('DOOR %s: %s' % (k, '; '.join(sorted(set(why[k])))[:300]))
if '--json' in sys.argv:
    json.dump({'windows': len(win), 'doors': {k: sorted(set(why[k])) for k in doors}, 'counts': {k: dict(v) for k, v in per.items()}},
              open(sys.argv[sys.argv.index('--json') + 1], 'w'), indent=1)
