# fdlist.py ROOT LANEDIR : every open fd of every process in this lane's pid namespace, at a hold (cross-lane fix, fd
# carry-over: the addendum after stage 2 of main-eng-review-cross-lane-rule-20261205.md). Read from the host /proc
# entries whose pid namespace is this one (as lanelist.py finds them), by host pid, before the release. Prints JSON:
# {"root": ROOT, "lanedir": LANEDIR, "procs": {host pid: {fd: readlink target, or null when it cannot be read}},
#  "unread": [host pids whose fd directory could not be listed]}.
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
json.dump(out, sys.stdout, ensure_ascii=True)
