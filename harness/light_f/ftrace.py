"""light_f: parse one traced step (strace -ff files + trace_hook.cjs files) into its read set, writes, programs,
network and environment reads (harness code, a measurement).

strace is run as: strace -f -ff -qq -y -s 4096 -e trace=<TRACED> -o <dir>/st <cmd>
"""
import glob
import json
import os
import re

TRACED = ("openat,execve,connect,mkdir,mkdirat,symlink,symlinkat,rename,renameat,renameat2,"
          "newfstatat,statx,access,faccessat,faccessat2,readlink,readlinkat,chdir")

LINE = re.compile(r'^(\w+)\((.*)\)\s+=\s+(-?\d+|\?)(.*)$')
FDPATH = re.compile(r'^(?:AT_FDCWD|\d+)<([^>]*)>')
STR = re.compile(r'"((?:[^"\\]|\\.)*)"')
WRITE_FLAGS = ("O_WRONLY", "O_RDWR", "O_CREAT", "O_TRUNC")


def _unesc(s):
    try:
        return bytes(s, "utf-8").decode("unicode_escape").encode("latin-1").decode("utf-8", "replace")
    except Exception:
        return s


def _join(base, p):
    if p.startswith("/"):
        return os.path.normpath(p)
    if base is None:
        return None
    return os.path.normpath(os.path.join(base, p))


def parse(dirp):
    """Returns dict: reads {path: 'ok'|'missing'|'dir'}, writes set, execs list, connects list, node records."""
    reads, writes, execs, connects = {}, set(), [], []
    for fn in sorted(glob.glob(os.path.join(dirp, "st.*"))):
        cwd = None
        with open(fn, errors="replace") as f:
            for raw in f:
                m = LINE.match(raw.strip())
                if not m:
                    continue
                sc, args, ret, rest = m.group(1), m.group(2), m.group(3), m.group(4)
                ok = ret != "?" and not ret.startswith("-")
                fdm = FDPATH.match(args)
                if fdm and args.startswith("AT_FDCWD"):
                    cwd = fdm.group(1)
                strs = [_unesc(s) for s in STR.findall(args)]
                if sc == "chdir":
                    if ok and strs:
                        cwd = _join(cwd, strs[0])
                    continue
                if sc == "execve":
                    if ok and strs:
                        execs.append({"prog": strs[0], "argv": strs[1:4]})
                    continue
                if sc == "connect":
                    pm = re.search(r'sin6?_port=htons\((\d+)\)', args)
                    am = re.search(r'inet_addr\("([^"]+)"\)|inet_pton\(AF_INET6, "([^"]+)"', args)
                    um = re.search(r'sun_path="([^"]+)"', args)
                    connects.append({"port": int(pm.group(1)) if pm else None,
                                     "addr": (am.group(1) or am.group(2)) if am else (um.group(1) if um else None),
                                     "ok": ok or "EINPROGRESS" in rest})
                    continue
                if not strs:
                    continue
                base = fdm.group(1) if fdm else cwd
                if sc in ("open", "openat"):
                    rm = re.search(r'^<([^>]*)>', rest.strip())
                    p = rm.group(1) if (ok and rm) else _join(base, strs[0])
                    if p is None:
                        continue
                    flags = args.split(",")[2] if args.count(",") >= 2 else ""
                    if any(w in flags for w in WRITE_FLAGS):
                        writes.add(p)
                        if "O_RDWR" not in flags:
                            continue
                    kind = ("dir" if "O_DIRECTORY" in flags else "ok") if ok else "missing"
                    if reads.get(p) != "ok":
                        reads[p] = kind if p not in reads or kind != "missing" else reads[p]
                elif sc in ("mkdir", "mkdirat", "symlink", "symlinkat"):
                    tgt = strs[-1]
                    p = _join(base if sc.endswith("at") else cwd, tgt) if sc != "symlinkat" else _join(_fdbase(args, cwd), tgt)
                    if p:
                        writes.add(p)
                elif sc.startswith("rename"):
                    if len(strs) >= 2:
                        p = _join(cwd, strs[1]) if sc == "rename" else _join(_second_fd(args, cwd), strs[1])
                        if p:
                            writes.add(p)
                else:  # stat / access / readlink: an existence or metadata read
                    p = _join(base if sc in ("newfstatat", "statx", "faccessat", "faccessat2", "readlinkat") else cwd, strs[0])
                    if p and p not in reads:
                        reads[p] = "ok" if ok else "missing"
    node = []
    for fn in sorted(glob.glob(os.path.join(dirp, "node-*.jsonl"))):
        recs = []
        for line in open(fn, errors="replace"):
            try:
                recs.append(json.loads(line))
            except ValueError:
                pass
        node.append({"pid": os.path.basename(fn)[5:-6], "recs": recs})
    return {"reads": reads, "writes": sorted(writes), "execs": execs, "connects": connects, "node": node}


def _fdbase(args, cwd):
    ms = re.findall(r'(?:AT_FDCWD|\d+)<([^>]*)>', args)
    return ms[-1] if ms else cwd


def _second_fd(args, cwd):
    ms = re.findall(r'(?:AT_FDCWD|\d+)<([^>]*)>', args)
    return ms[1] if len(ms) >= 2 else (ms[0] if ms else cwd)


def summarize(t):
    env_names, enum_procs, net = set(), [], []
    for n in t["node"]:
        argv = next((r for r in n["recs"] if "argv" in r), {})
        for r in n["recs"]:
            if "env" in r:
                env_names.add(r["env"])
            elif r.get("enum"):
                enum_procs.append(argv.get("argv"))
            elif "net" in r:
                net.append({"method": r["net"], "url": r["url"], "argv": argv.get("argv")})
    progs = sorted({e["prog"] for e in t["execs"]})
    return {"env_names": sorted(env_names), "enum_procs": enum_procs, "net": net, "programs": progs,
            "node_procs": len(t["node"]), "connects": t["connects"]}
