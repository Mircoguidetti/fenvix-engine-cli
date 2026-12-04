"""Per-test results from the runner's own report, normalised to ``{"<file>::<name>": outcome}``.

Formats (suite spec field ``report_format``):
  junit      Vitest ``--reporter=junit`` and node:test ``--test-reporter=junit``: testcase ``classname`` (Vitest: the
             file path relative to the Vitest root) or ``file`` attribute, ``name`` the test's full title.
  jest-json  Jest ``--json --outputFile``: testResults[].name (absolute path, made relative to the base dir),
             assertionResults[] ancestorTitles + title joined with " > ".
  fenvix     ``fenvix-run node``'s ``<out>/outcomes.json`` ({"outcomes": {nodeid: outcome}}), used for an engine run
             only when the runner's own report was not written.
Outcomes: passed | failed | skipped (todo, pending, disabled count as skipped; error counts as failed). A file that
fails to load with no test in it gets the id ``<file>::(file)`` with outcome failed. Duplicate ids get ``#2``, ``#3``.
"""
from __future__ import annotations

import json
import os
import xml.etree.ElementTree as ET

SEP = " > "


def _norm(o: str) -> str:
    o = (o or "").lower()
    if o in ("passed", "pass", "ok"):
        return "passed"
    if o in ("skipped", "skip", "pending", "todo", "disabled"):
        return "skipped"
    return "failed"


def _add(res: dict, tid: str, outcome: str) -> None:
    if tid in res:
        k = 2
        while f"{tid}#{k}" in res:
            k += 1
        tid = f"{tid}#{k}"
    res[tid] = outcome


def _rel(path: str, base: str | None) -> str:
    if base and os.path.isabs(path):
        try:
            return os.path.relpath(path, base)
        except ValueError:
            return path
    return path


def parse_junit(path: str, base: str | None = None) -> dict:
    res: dict = {}
    root = ET.parse(path).getroot()
    for suite in root.iter("testsuite"):
        cases = suite.findall("testcase")
        for c in cases:
            f = _rel(c.get("file") or c.get("classname") or suite.get("name") or "?", base)
            if c.find("failure") is not None or c.find("error") is not None:
                o = "failed"
            elif c.find("skipped") is not None:
                o = "skipped"
            else:
                o = "passed"
            _add(res, f"{f}::{c.get('name')}", o)
        if not cases and not suite.findall("testsuite") and int(suite.get("errors") or 0) + int(suite.get("failures") or 0):
            _add(res, f"{_rel(suite.get('name') or '?', base)}::(file)", "failed")
    return res


def parse_jest_json(path: str, base: str | None = None) -> dict:
    res: dict = {}
    data = json.load(open(path))
    for tr in data.get("testResults", []):
        f = _rel(tr.get("name") or tr.get("testFilePath") or "?", base)
        ars = tr.get("assertionResults") or []
        for a in ars:
            name = SEP.join([*(a.get("ancestorTitles") or []), a.get("title") or ""])
            _add(res, f"{f}::{name}", _norm(a.get("status")))
        if not ars and (tr.get("status") == "failed" or tr.get("testExecError") or tr.get("failureMessage")):
            _add(res, f"{f}::(file)", "failed")
    return res


def parse_fenvix(path: str, base: str | None = None) -> dict:
    res: dict = {}
    data = json.load(open(path))
    for nid, o in sorted((data.get("outcomes") or {}).items()):
        f, _, name = nid.partition("::")
        # fenvix joins describe blocks and the test name with '::'; the runners' reports (JUnit, Jest) with ' > '
        name = SEP.join(name.split("::"))
        _add(res, f"{_rel(f, base)}::{name or '(file)'}", _norm(o))
    return res


def align(runs: list[dict], known: set) -> list[dict]:
    """fenvix ids join describe blocks and name with '::', so a test name that itself holds '::' (e.g. "an explicit
    ::uuid cast") is read back split at the wrong place. Rename such an id to the one known id (from the serial
    reports) that is the same text once every ' > ' is read as '::'. Only exact, unique matches are renamed; the
    rest stay as they are and still count as missing."""
    def key(t):
        f, _, n = t.partition("::")
        return f + "::" + n.replace(SEP, "::")
    by_key: dict = {}
    for t in known:
        by_key.setdefault(key(t), []).append(t)
    out = []
    for res in runs:
        new = {}
        for t, o in res.items():
            m = by_key.get(key(t), []) if t not in known else []
            new[m[0] if len(m) == 1 else t] = o
        out.append(new)
    return out


PARSERS = {"junit": parse_junit, "jest-json": parse_jest_json, "fenvix": parse_fenvix}


def read(fmt: str, path: str, base: str | None = None) -> dict:
    return PARSERS[fmt](path, base)
