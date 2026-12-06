# fdlist.py ROOT LANEDIR : every open fd of every process in this lane's pid namespace, at a hold (cross-lane fix, fd
# carry-over: the addendum after stage 2 of main-eng-review-cross-lane-rule-20261205.md). Read from the host /proc
# entries whose pid namespace is this one (as lanelist.py finds them), by host pid, before the release. Prints JSON:
# {"root": ROOT, "lanedir": LANEDIR, "procs": {host pid: {fd: readlink target, or null when it cannot be read}},
#  "unread": [host pids whose fd directory could not be listed],
#  "socks": {inode: {"proto": tcp|tcp6|udp|udp6, "local": [addr, port], "remote": [addr, port], "state": hex}
#            or {"proto": "unix", "path": bound name or "*", "peer": peer inode, "state": ss state}
#            or {"proto": "netlink", "family": n}}}.
# CL-A3 (main-eng-review-cross-lane-rule-20261205.md, amendment after rekey's identity runs): each socket fd's peer at
# the hold, by inode: inet from /proc/<pid>/net/{tcp,tcp6,udp,udp6} (the process's own network namespace), unix from
# `ss -xanH` run here (the lane's namespace; /proc/net/unix has no peer). A socket in no table is left out: its peer
# is unread (analyze_m.py: `any`).
# Targets are the raw link text (surrogate escapes kept), as this process sees it: a file in the lane's tree reads as
# ROOT/<lane path>; analyze_m.py classifies them. No process is matched by name and none is left out here: the
# analysis keeps the job's own pids (the record's host pids).
import json, os, sys
R, S = sys.argv[1].rstrip('/'), sys.argv[2].rstrip('/')
out = {'root': R, 'lanedir': S, 'procs': {}, 'unread': []}
me = os.getpid()
try: myns = os.readlink('/proc/self/ns/pid')
except OSError: myns = None
for d in os.listdir('/proc'):
    if not d.isdigit() or int(d) == me: continue
    try:
        if os.readlink('/proc/%s/ns/pid' % d) != myns: continue
    except OSError: continue
    try:
        with open('/proc/%s/status' % d) as st:
            if any(x.startswith('Tgid:') and x.split()[1] != d for x in st): continue   # a thread entry: its table is the tgid's
    except OSError: pass
    try: fds = os.listdir('/proc/%s/fd' % d)
    except OSError: out['unread'].append(int(d)); continue
    m = {}
    for n in fds:
        try: m[n] = os.fsdecode(os.readlink('/proc/%s/fd/%s' % (d, n)))
        except OSError: m[n] = None
    out['procs'][d] = m
import socket, struct, subprocess
def inet(h, v6):
    a, p = h.split(':')
    if not v6: return socket.inet_ntop(socket.AF_INET, struct.pack('<I', int(a, 16))), int(p, 16)
    b = b''.join(struct.pack('<I', int(a[i:i + 8], 16)) for i in range(0, 32, 8))
    return socket.inet_ntop(socket.AF_INET6, b), int(p, 16)
want = {l[8:-1] for m in out['procs'].values() for l in m.values() if l and l.startswith('socket:[')}
socks, seen = {}, set()
for d in out['procs']:
    try: ns = os.readlink('/proc/%s/ns/net' % d)
    except OSError: continue
    if ns in seen: continue
    seen.add(ns)
    for pr in ('tcp', 'tcp6', 'udp', 'udp6'):
        try: lines = open('/proc/%s/net/%s' % (d, pr)).read().split('\n')[1:]
        except OSError: continue
        for x in lines:
            c = x.split()
            if len(c) < 10 or c[9] not in want: continue
            socks[c[9]] = {'proto': pr, 'local': inet(c[1], pr.endswith('6')), 'remote': inet(c[2], pr.endswith('6')), 'state': c[3]}
    try: lines = open('/proc/%s/net/netlink' % d).read().split('\n')[1:]   # a netlink socket's peer is the kernel (M3b judges its sends)
    except OSError: lines = []
    for x in lines:
        c = x.split()
        if len(c) >= 10 and c[9] in want: socks[c[9]] = {'proto': 'netlink', 'family': c[1]}
try:
    try: mynet = os.readlink('/proc/self/ns/net')
    except OSError: mynet = None
    for x in subprocess.run(['ss', '-xanH'], capture_output=True, text=True, timeout=20).stdout.split('\n'):
        c = x.split()
        if len(c) < 8 or c[-3] not in want: continue
        socks.setdefault(c[-3], {'proto': 'unix', 'path': ' '.join(c[4:-3]), 'peer': c[-1], 'state': c[1], 'netns': mynet})
except (OSError, subprocess.SubprocessError): pass
out['socks'] = socks
json.dump(out, sys.stdout, ensure_ascii=True)
