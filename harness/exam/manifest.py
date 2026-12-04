#!/usr/bin/env python3
"""Manifests of the exam and of its corpus, and the guard that keeps builders out of them.

    python3 harness/exam/manifest.py write                 (claude/exam-machine only: rewrite both manifests)
    python3 harness/exam/manifest.py check [--ref REF]     (the guard)

Two manifests, ``sha256sum`` format, paths relative to the repository root:
  harness/exam/MANIFEST.sha256          every file under harness/exam/ except harness/exam/corpus/ and the manifests
  harness/exam/corpus/MANIFEST.sha256   every file under harness/exam/corpus/ except its manifest

check: the authoritative manifests are the ones on ``REF`` (default ``origin/claude/exam-machine``, read with
``git show``); the working tree's files under harness/exam/ must be exactly those files with those hashes (no file
changed, added or removed) and the local manifests must equal the authoritative ones. A tree without harness/exam/
passes (a branch that predates the exam). Exit 0 clean, 1 a difference (listed), 2 the reference is unreadable.
"""
from __future__ import annotations

import argparse
import hashlib
import os
import subprocess
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
EXAM = "harness/exam"
CORPUS = "harness/exam/corpus"
MANIFESTS = (f"{EXAM}/MANIFEST.sha256", f"{CORPUS}/MANIFEST.sha256")
SKIP_DIRS = {"__pycache__", ".pytest_cache"}


def files_under(top: str) -> list[str]:
    out = []
    for d, dirs, fs in os.walk(os.path.join(ROOT, top)):
        dirs[:] = sorted(x for x in dirs if x not in SKIP_DIRS)
        for f in sorted(fs):
            if f.endswith(".pyc"):
                continue
            out.append(os.path.relpath(os.path.join(d, f), ROOT))
    return sorted(p for p in out if p not in MANIFESTS)


def sha(path: str) -> str:
    h = hashlib.sha256()
    with open(os.path.join(ROOT, path), "rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""):
            h.update(b)
    return h.hexdigest()


def current() -> dict[str, dict[str, str]]:
    allf = files_under(EXAM)
    corpus = [p for p in allf if p.startswith(CORPUS + "/")]
    exam = [p for p in allf if not p.startswith(CORPUS + "/")]
    return {MANIFESTS[0]: {p: sha(p) for p in exam}, MANIFESTS[1]: {p: sha(p) for p in corpus}}


def render(m: dict[str, str]) -> str:
    return "".join(f"{h}  {p}\n" for p, h in sorted(m.items()))


def parse(text: str) -> dict[str, str]:
    out = {}
    for line in text.splitlines():
        if line.strip():
            h, p = line.split(None, 1)
            out[p.strip()] = h
    return out


def write() -> int:
    for path, m in current().items():
        open(os.path.join(ROOT, path), "w").write(render(m))
        print(f"{path}: {len(m)} files")
    return 0


def check(ref: str) -> int:
    if not os.path.isdir(os.path.join(ROOT, EXAM)):
        print(f"no {EXAM}/ in this tree: nothing to guard")
        return 0
    bad = []
    cur = current()
    for path in MANIFESTS:
        r = subprocess.run(["git", "-C", ROOT, "show", f"{ref}:{path}"], capture_output=True, text=True)
        if r.returncode:
            print(f"cannot read {ref}:{path}: {r.stderr.strip()}")
            return 2
        auth = parse(r.stdout)
        local = os.path.join(ROOT, path)
        if not os.path.exists(local) or open(local).read() != r.stdout:
            bad.append(f"{path}: differs from {ref}")
        have = cur[path]
        for p in sorted(set(auth) | set(have)):
            if p not in have:
                bad.append(f"removed: {p}")
            elif p not in auth:
                bad.append(f"added: {p}")
            elif have[p] != auth[p]:
                bad.append(f"changed: {p} (sha256 {have[p][:12]}, manifest {auth[p][:12]})")
    for b in bad:
        print(b)
    print(f"exam guard: {'FAIL' if bad else 'ok'} ({len(bad)} difference(s) against the manifests of {ref})")
    return 1 if bad else 0


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("write")
    c = sub.add_parser("check")
    c.add_argument("--ref", default="origin/claude/exam-machine")
    a = ap.parse_args(argv)
    return write() if a.cmd == "write" else check(a.ref)


if __name__ == "__main__":
    sys.exit(main())
