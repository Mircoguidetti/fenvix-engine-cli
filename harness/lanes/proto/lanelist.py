# lanelist.py ROOT MAIN WORKERS_FILE [HOOK_FILE] : every process alive in the lane's pid namespace, except the lane init
# (pid 1), the runner main, the workers the runner plugin reported, the processes the engine's hooks started outside the
# job's tree (HOOK_FILE, e.g. the lane's database server; R9-2), and this lister. Never matched by name: a leaked `node` or
# `sh` is listed like anything else, including a process reparented to the lane init. Prints "pid ppid comm".
# Step 0 prototype changes (from the probe r2/lanelist.py): the runner main's ancestors (the package manager and the
# shell that started it, which wait for it) and the hook processes' descendants (the lane server's backends) are left
# out too; both are outside the job's file work. MAIN 0 (the runner never reached the pre hold) leaves out nothing more.
import os, sys
R, main, wf = sys.argv[1], int(sys.argv[2]), sys.argv[3]
try: workers = {int(x) for x in open(wf).read().split()}
except OSError: workers = set()
hooks = set()
try: hooks = {int(x) for x in open(sys.argv[4]).read().split()} if len(sys.argv) > 4 else set()
except OSError: pass
me = os.getpid()
procs = {}
for d in os.listdir(R + '/proc'):
    if not d.isdigit(): continue
    try: st = open('%s/proc/%s/stat' % (R, d)).read()
    except OSError: continue
    rest = st[st.rindex(')') + 2:].split()
    procs[int(d)] = (int(rest[1]), rest[0], st[st.index('(') + 1:st.rindex(')')])
skip = {1, main, me} | workers
p = main
while p in procs and p not in (0, 1): p = procs[p][0]; skip.add(p)   # the main's ancestors
def under(pid, roots):
    seen = set()
    while pid in procs and pid not in seen:
        if pid in roots: return True
        seen.add(pid); pid = procs[pid][0]
    return False
# the host pid of each lane pid (method change M4: the analysis matches leftovers against the record, which has host
# pids): the host /proc entries in this lane's pid namespace, by their NSpid
host = {}
try:
    myns = os.readlink('/proc/self/ns/pid')
    for d in os.listdir('/proc'):
        if not d.isdigit(): continue
        try:
            if os.readlink('/proc/%s/ns/pid' % d) != myns: continue
            for line in open('/proc/%s/status' % d):
                if line.startswith('NSpid:'): host[int(line.split()[-1])] = int(d)
        except OSError: pass
except OSError: pass
for pid in sorted(procs):
    ppid, state, comm = procs[pid]
    if pid in skip or state == 'Z' or under(pid, hooks): continue
    print(pid, ppid, comm.replace('\\', '\\\\').replace('\n', '\\n').replace('\x1f', '\\x1f').replace(' ', '\\x20').replace('=', '\\x3d'), 'host=%s' % host.get(pid, '?'))   # newline-path fix: comm encoded (one line, one field)
