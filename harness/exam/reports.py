"""Per-test results from the runner's own report, normalised to ``{"<file>::<name>": outcome}``.

Formats (suite spec field ``report_format``):
  junit      Vitest ``--reporter=junit`` and node:test ``--test-reporter=junit``: testcase ``classname`` (Vitest: the
             file path relative to the Vitest root) or ``file`` attribute, ``name`` the test's full title.
  jest-json  Jest ``--json --outputFile``: testResults[].name (absolute path, made relative to the base dir),
             assertionResults[] ancestorTitles + title joined with " > ".
  fenvix     ``fenvix-run node``'s ``<out>/outcomes.json`` ({"outcomes": {nodeid: outcome}}), used for an engine run
             only when the runner's own report was not written. A Vitest project tag after the file
             (``<file>@@<project>``) is dropped, as the runners' reports carry none.
Outcomes: passed | failed | skipped (todo, pending, disabled count as skipped; error counts as failed). A file that
fails to load with no test in it gets the id ``<file>::(file)`` with outcome failed. Duplicate ids get ``#2``, ``#3``.
"""
from __future__ import annotations

import json
import os
import re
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
        # under Vitest projects fenvix names the project after the file ('<file>@@<project>'); JUnit does not
        f = f.split("@@", 1)[0]
        # fenvix joins describe blocks and the test name with '::'; the runners' reports (JUnit, Jest) with ' > '
        name = SEP.join(name.split("::"))
        _add(res, f"{_rel(f, base)}::{name or '(file)'}", _norm(o))
    return res


def align(runs: list[dict], known: set) -> list[dict]:
    """fenvix ids join describe blocks and name with '::', so a test name that itself holds '::' (e.g. "an explicit
    ::uuid cast") is read back split at the wrong place. Rename such an id to the one known id (from the serial
    reports) that is the same text once every ' > ' is read as '::'. More spellings differ between the two formats
    (drydock, 2026-12-05: 114 tests read as missing on both sides):
      * fenvix numbers a repeated name "name #2" where the JUnit reading above gives "name#2";
      * a newline or tab of the name: an XML attribute value reads it back as a space (XML 1.0 3.3.3); a "\r\n"
        is one line end (2.11), so one space (plur, 2026-12-05);
      * a C0 or C1 control character of the name (U+0000-U+001F but tab/newline/CR, U+007F-U+009F): Vitest's JUnit
        reporter drops it, so two names that differ only there become one repeated name, "name" and "name#2".
    Only exact, unique matches are renamed (a repeated one to its next free "#k" that the serial reports hold); the rest
    stay as they are and still count as missing."""
    def key(t):
        f, _, n = t.partition("::")
        n = re.sub(r"[\r\n\t]", " ", n.replace(SEP, "::").replace("\r\n", "\n"))
        n = _CTRL.sub("", n)
        return f + "::" + re.sub(r" #(\d+)$", r"#\1", n)
    by_key: dict = {}
    for t in known:
        by_key.setdefault(key(t), []).append(t)
    out = []
    for res in runs:
        new = {t: o for t, o in res.items() if t in known}  # exact ids first: they keep their own name
        for t, o in res.items():
            if t in known:
                continue
            m = by_key.get(key(t), [])
            target = t
            if len(m) == 1:
                target, k = m[0], 2
                while target in new and f"{m[0]}#{k}" in known:
                    target, k = f"{m[0]}#{k}", k + 1
                if target in new:
                    target = t
            new[target] = o
        out.append(new)
    return out


_CTRL = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f-\x9f]")


PARSERS = {"junit": parse_junit, "jest-json": parse_jest_json, "fenvix": parse_fenvix}


def read(fmt: str, path: str, base: str | None = None) -> dict:
    return PARSERS[fmt](path, base)
