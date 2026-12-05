# snap.py STORE : one line per entry of every upper dir of a lane store, in lane paths:
# path, type, inode, ctime_ns, size, mode, uid, gid, overlay xattrs. Entries include whiteouts (char 0/0).
import os, sys, stat, json
S = sys.argv[1]; out = []
for line in open(S + '/mounts'):
    i, M = line.split(' ', 1); M = M.strip(); base = S + '/u/' + i
    for root, dirs, files in os.walk(base):
        for n in dirs + files:
            p = os.path.join(root, n); st = os.lstat(p)
            lane = (M.rstrip('/') + p[len(base):]) or '/'
            try: xa = sorted((k, os.getxattr(p, k, follow_symlinks=False).hex()) for k in os.listxattr(p, follow_symlinks=False) if k.startswith('trusted.overlay'))
            except OSError: xa = []
            t = 'd' if stat.S_ISDIR(st.st_mode) else ('w' if stat.S_ISCHR(st.st_mode) and st.st_rdev == 0 else ('l' if stat.S_ISLNK(st.st_mode) else 'f'))
            out.append([lane, t, st.st_ino, st.st_ctime_ns, st.st_size, st.st_mode, st.st_uid, st.st_gid, xa])
json.dump(out, sys.stdout)
