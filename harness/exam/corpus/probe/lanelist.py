# lanelist.py ROOT MAIN WORKERS_FILE [HOOK_FILE] : every process alive in the lane's pid namespace, except the lane init
# (pid 1), the runner main, the workers the runner plugin reported, the processes the engine's hooks started outside the
# job's tree (HOOK_FILE, e.g. the lane's database server; R9-2), and this lister. Never matched by name: a leaked `node` or
# `sh` is listed like anything else, including a process reparented to the lane init. Prints "pid ppid comm".
import os, sys
R, main, wf = sys.argv[1], int(sys.argv[2]), sys.argv[3]
try: workers = {int(x) for x in open(wf).read().split()}
except OSError: workers = set()
try: workers |= {int(x) for x in open(sys.argv[4]).read().split()} if len(sys.argv) > 4 else set()
except OSError: pass
me = os.getpid()
for d in sorted(os.listdir(R + '/proc'), key=lambda x: (len(x), x)):
    if not d.isdigit(): continue
    pid = int(d)
    if pid in (1, main, me) or pid in workers: continue
    try: st = open('%s/proc/%d/stat' % (R, pid)).read()
    except OSError: continue
    rest = st[st.rindex(')') + 2:].split()
    if rest[0] == 'Z': continue   # already exited, waiting for its parent
    print(pid, rest[1], st[st.index('(') + 1:st.rindex(')')])
