"""Wave 2 tests (plan `main-eng-review-target20-wider-20261201.md`, section 5, W1-W14, plus W15 for the founder's
pays-for-CI requirement): `python3 -m unittest -v test_n1 test_wave2` in harness/target20/. No network.

Founder decisions (2026-12-01, in chat): T3 confirmed (no category race, stop at 20 + 5 spares, rank by DECLARED);
second message the same day: the market rule is "the app is a company's product" (organization + paid offer);
`PAYS_FOR_CI_ROLE = information` (recorded only).

Each test carries a card: protects / fails_when / fails first because / no_claim.
"""
from __future__ import annotations

import json
import os
import shutil
import sys
import tempfile
import unittest
from unittest import mock

HERE = os.path.dirname(os.path.abspath(__file__))
os.environ["T20_CACHE"] = tempfile.mkdtemp(prefix="t20-cache-")
sys.path.insert(0, HERE)
import yamlpick as Y  # noqa: E402
import pipeline as P  # noqa: E402
import rules as RL  # noqa: E402
import reader as R  # noqa: E402
import report as REP  # noqa: E402

SHA = "0" * 40
WF = ".github/workflows/ci.yml"


def card(protects, fails_when, first, no_claim):
    return f"protects: {protects}; fails_when: {fails_when}; fails first because: {first}; no_claim: {no_claim}"


def cell(ok=True):
    return {"pass": ok, "evidence": "https://example.invalid/e", "note": ""}


class Stub(Y.Repo):
    def __init__(self, files, repo="o/r"):
        super().__init__(repo, SHA, sorted(files))
        self.files = files

    def get(self, path):
        return self.files.get(path)


def wf(runs_on, matrix=None, run="npx jest"):
    l = ["name: ci", "on:", "  push:", "    branches: [main]", "jobs:", "  test:", f"    runs-on: {runs_on}"]
    if matrix:
        l += ["    strategy:", "      matrix:"] + [f"        {k}: {v}" for k, v in matrix.items()]
    l += ["    services:", "      postgres:", "        image: postgres:16", "    steps:", "      - uses: actions/checkout@v4",
          f"      - run: {run}"]
    return "\n".join(l) + "\n"


class World:
    """Temporary pipeline world (like test_n1.World) with A0 request numbers, read_at and pays-for-CI picks."""

    def __init__(self):
        self.tmp = tempfile.mkdtemp(prefix="t20-w2-")
        self.A, self.A0, self.B, self.picks = {}, {}, {}, {}
        self.k3dir, self.pardir = os.path.join(self.tmp, "k3"), os.path.join(self.tmp, "parallel")
        self.paydir = os.path.join(self.tmp, "pays")
        for d in (self.k3dir, self.pardir, self.paydir):
            os.makedirs(d)
        self.cf = os.path.join(self.tmp, "canary_failed.json")
        self.hits = []

    def add(self, i, par="no", k3=None, b=None, runner="jest", wave=2, pays="yes", a=None, stars=None, a0=None):
        r = f"o/r{i:03d}"
        self.hits.append(r)
        self.A0[r] = dict({"repo": r, "status": 200, "full_name": r, "owner_type": "Organization",
                           "stars": stars if stars is not None else 10000 - i, "pushed_at": "2026-11-29T00:00:00Z",
                           "fork": False, "archived": False, "default_branch": "main", "description": "",
                           "topics": [], "is_template": False, "url": f"https://api.github.com/repos/{r}",
                           "read_at": "2026-12-02T00:00:00Z", "_request": 30 if wave == 2 else 10}, **(a0 or {}))
        self.A[r] = dict({"repo": r, "sha": SHA, "tree": {"status": 200, "kept": [], "n_kept": 0},
                          "commits": {"last_commit": {"sha": SHA, "date": "2026-11-28T00:00:00Z", "url": "u"},
                                      "urls": ["u"], "agent": []},
                          "contributors": {"status": 200, "url": "u", "n_humans": 3},
                          "closed": {"status": 200, "n": 9, "url": "u", "route": "search"},
                          "read_at": "2026-12-02T00:00:00Z", "_request": 31 if wave == 2 else 11}, **(a or {}))
        self.picks[r] = {"workflow_file": "ci.yml", "workflow_path": WF, "test_workflow_file": WF, "caller_job": None,
                         "test_job_names": ["test"], "events": [{"event": "push"}], "runner": runner,
                         "jobs": [{"job_id": "test", "postgres": "u services.postgres", "runner": runner,
                                   "evidence": {"runner": ["u step: npx jest"]}}], "ci_parallel": ["no", "x"]}
        json.dump({"value": par, "evidence": f"e{i}", "config_url": "", "note": ""},
                  open(os.path.join(self.pardir, r.replace("/", "__") + ".json"), "w"))
        if pays is not None:
            json.dump({"value": pays, "kind": {"yes": "self-hosted", "no": "github-hosted"}.get(pays, "unknown"),
                       "label": "x", "evidence": "u#L7"},
                      open(os.path.join(self.paydir, r.replace("/", "__") + ".json"), "w"))
        if k3 is not None:
            json.dump(k3, open(os.path.join(self.k3dir, r.replace("/", "__") + ".json"), "w"))
        if b is not None:
            self.B[r] = dict(b, repo=r, sha=SHA)
        return r

    def __enter__(self):
        res = {"A": self.A, "A0": self.A0, "B": self.B, "H": {}, "E": {}}
        self.patches = [mock.patch.object(P, "results", lambda mode: res[mode]),
                        mock.patch.object(P, "hits_repos", lambda: list(self.hits)),
                        mock.patch.object(P, "load_pick", lambda r: self.picks.get(r)),
                        mock.patch.object(P, "pending_b", lambda: set()),
                        mock.patch.object(P, "K3DIR", self.k3dir),
                        mock.patch.object(P, "PARDIR", self.pardir),
                        mock.patch.object(P, "PAYDIR", self.paydir, create=True),
                        mock.patch.object(P, "CANARY_FAILED", self.cf),
                        mock.patch.object(RL, "raw", lambda *a, **k: None),
                        mock.patch.object(RL, "http_json", lambda u: {"status": 404, "data": None}),
                        mock.patch.object(RL, "real_app", lambda *a, **k: cell()),
                        mock.patch.object(RL, "agents", lambda *a, **k: cell()),
                        mock.patch.object(RL, "company_product", lambda *a, **k: cell(), create=True)]
        for x in self.patches:
            x.start()
        return self

    def __exit__(self, *a):
        for x in self.patches:
            x.stop()
        shutil.rmtree(self.tmp, ignore_errors=True)


K3_NO = {"k3": "no", "route": "search", "canary": {"url": "https://api.github.com/search/code?q=c"}, "hits": []}


def read(mins, n=5):
    return {"k3": K3_NO, "category": "K1",
            "runs": {"chosen_event": "push", "declared_min": mins, "n": n, "runs": [{"api_url": "u", "label": None}]}}


def rows_by_repo():
    return {x["url"].split("github.com/")[1]: x for x in P.evaluate()}


# --------------------------------------------------------------------------- W1, W2: names
class Names(unittest.TestCase):
    def test_W1_dedupe_lowercase_and_a0_index(self):
        tmp = tempfile.mkdtemp()
        try:
            os.makedirs(os.path.join(tmp, "hits"))
            open(os.path.join(tmp, "hits", "q1.jsonl"), "w").write(json.dumps({"repo": "Foo/Bar"}) + "\n"
                                                                    + json.dumps({"repo": "a/old"}) + "\n")
            open(os.path.join(tmp, "hits", "q7.jsonl"), "w").write(json.dumps({"repo": "foo/bar"}) + "\n"
                                                                    + json.dumps({"repo": "a/new"}) + "\n")
            with mock.patch.object(P, "HITS", os.path.join(tmp, "hits"), create=True):
                self.assertEqual(P.hits_repos(), ["Foo/Bar", "a/old", "a/new"])
            a0 = {"Foo/Bar": {"repo": "Foo/Bar", "status": 200, "full_name": "Foo/Bar"},
                  "a/old": {"repo": "a/old", "status": 200, "full_name": "a/new"},
                  "a/new": {"repo": "a/new", "status": 200, "full_name": "a/new"}}
            idx = P.a0_index(a0)
            self.assertIs(idx["a/old"], a0["a/old"])
            self.assertEqual(idx["a/new"]["full_name"], "a/new")
            self.assertEqual(idx["foo/bar"]["full_name"], "Foo/Bar")
            base = {"owner_type": "Organization", "stars": 1, "pushed_at": "2026-11-29T00:00:00Z", "fork": False,
                    "archived": False, "default_branch": "main", "_request": 10}
            for v in a0.values():
                v.update(base)
            with mock.patch.object(P, "results", lambda m: a0), \
                    mock.patch.object(P, "hits_repos", lambda: ["Foo/Bar", "a/old", "a/new"]):
                self.assertEqual(sorted(d["full_name"] for d in P.prefiltered()), ["Foo/Bar", "a/new"])
        finally:
            shutil.rmtree(tmp)
    test_W1_dedupe_lowercase_and_a0_index.__doc__ = card(
        "one A0 entry keyed Foo/Bar; one pre-filtered row a/new", "two entries/rows, or key lowercased",
        "exact-string dedupe", "transfers after A0")

    def test_W2_renamed_repo_pick_and_b_entry(self):
        with World() as w:
            r = w.add(1, k3=K3_NO)
            w.A0["o/old"] = dict(w.A0.pop(r), repo="o/old", default_branch="trunk")
            w.hits = ["o/old"]
            self.assertEqual(P.a0_of(r, P.a0_index(w.A0))["default_branch"], "trunk")
            ent = P.plan_b(50)[0]
            self.assertEqual([e["repo"] for e in ent], [r])
            self.assertEqual(ent[0]["default_branch"], "trunk")
    test_W2_renamed_repo_pick_and_b_entry.__doc__ = card(
        "plan_b entry for a renamed repo (A0 requested as o/old, full_name o/r001) has A0's default_branch",
        "KeyError or no entry", "`a0[r]` lookups by full_name", "pick quality")


# --------------------------------------------------------------------------- W3, W8, W9: entries
class Entries(unittest.TestCase):
    def test_W3_wave1_rows_not_reread_9f_entries(self):
        with World() as w:
            for i in range(60):  # K3 at 60 screened: the old stop rule would skip it
                w.add(300 + i, b=dict(read(12.0), category="K3"), wave=1)
            old = w.add(1, b=read(42.0), wave=1)
            skipped = w.add(2, b={"k3": dict(K3_NO, k3="K3"), "category": "K3",
                                  "runs": {"skipped": "category K3 has stopped counting"}}, wave=1)
            ent = P.plan_b(50)[0]
            self.assertEqual([e["repo"] for e in ent if e["repo"] in (old, skipped)], [skipped])
            self.assertIn("n1_9f", ent[0])
            self.assertEqual(rows_by_repo()[old]["DECLARED_min"], 42.0)
    test_W3_wave1_rows_not_reread_9f_entries.__doc__ = card(
        "no new entry for a wave-1 row read by B; a K3 row skipped by the old stop rule gets a 9f entry although K3 "
        "stopped at 60", "new entry, changed cell, or no 9f entry", "caps stop K3 (still_counting)", "DECLARED values")

    def test_W8_wave2_c10_drop_before_k3(self):
        with World() as w:
            r2 = w.add(1, par="yes", wave=2)
            r1 = w.add(2, par="yes", k3=K3_NO, wave=1)
            ent, todo = P.plan_b(50, dry=True)[:2]
            self.assertEqual(todo, [])
            self.assertEqual(ent, [])
            rows = rows_by_repo()
            self.assertEqual(rows[r2]["decision"], "dropped")
            self.assertEqual(rows[r2]["category"], "not checked (wave 2 C10 drop)")
            self.assertEqual(rows[r1]["category"], "K1")
    test_W8_wave2_c10_drop_before_k3.__doc__ = card(
        "wave-2 parallel row: dropped, category 'not checked', no K3 to-do; wave-1 dropped row keeps its category",
        "row in k3_todo or wave-1 category lost", "K3 to-do before the drop", "K3 class of dropped rows")

    def test_W9_run_for_all_categories(self):
        with World() as w:
            for i in range(60):  # K2 at 60 screened: old run_for = counting categories leaves K2 out
                w.add(300 + i, b=dict(read(12.0), category="K2"), runner="pytest", wave=1)
            w.add(1, k3=K3_NO, runner="pytest")
            w.add(2, k3=K3_NO, runner="jest")
            ent = P.plan_b(50)[0]
            self.assertEqual(len(ent), 2)
            self.assertTrue(all(e["run_for"] == ["K1", "K2", "K3"] for e in ent))
    test_W9_run_for_all_categories.__doc__ = card(
        "B entries with run_for = all three categories", "no entry or runs skipped", "run_for = counting",
        "qualify status")


# --------------------------------------------------------------------------- W4: pool import
class Pool(unittest.TestCase):
    def test_W4_import_pool_rows(self):
        import import_pool as IP
        rows = [{"repo": "A/one", "pairs": ["postgres x manage.py"], "paths": [WF]},
                {"repo": "A/two", "pairs": ["postgres x yarn test"], "paths": [WF]},
                {"repo": "A/three", "pairs": ["mysql x pytest"], "paths": [WF]},
                {"repo": "Seen/Repo", "pairs": ["postgres x pytest"], "paths": [WF]}]
        out = IP.select(rows, {"seen/repo"})
        self.assertEqual([d["repo"] for d in out], ["A/two"])
        self.assertEqual(out[0]["source"], "dbsc@85b36b24")
    test_W4_import_pool_rows.__doc__ = card(
        "only the postgres x yarn test row in q7, dbsc spelling", "any other", "script new", "dbsc completeness")


# --------------------------------------------------------------------------- W5: A0 batch
class Batch(unittest.TestCase):
    def test_W5_a0_3000(self):
        R.check_batch("A0", 3000)
        with self.assertRaises(AssertionError):
            R.check_batch("A0", 3001)
    test_W5_a0_3000.__doc__ = card("a 3,000-entry A0 request is accepted", "assert error", "caps A0 300",
                                   "REST budget")


# --------------------------------------------------------------------------- W6, W7: stop rule and ranking
def qrow(i, mins, cat="K1"):
    return {"url": f"https://github.com/o/q{i:03d}", "category": cat, "decision": "qualifies", "DECLARED_min": mins,
            "n": 5, "event": "push", "ci_parallel": "no", "declared_api_url": "u", "pays_for_ci": "yes"}


class StopRank(unittest.TestCase):
    def test_W6_stop_rule(self):
        rows = [qrow(i, 40 if i < 2 else 12) for i in range(24)]
        self.assertFalse(P.t3_stop(rows)[0])
        self.assertTrue(P.t3_stop(rows + [qrow(99, 11)])[0])
        rows1 = [qrow(i, 40 if i < 1 else 12) for i in range(25)]
        self.assertFalse(P.t3_stop(rows1)[0])
    test_W6_stop_rule.__doc__ = card(
        "24 qualifying (2 >= 30): continue; +1: stop; 25 with 1 >= 30: continue", "wrong stop", "caps/direction gate",
        "spares order")

    def test_W7_rank_t3(self):
        rows = [qrow(0, 12, "K1"), qrow(1, 40, "K2"), qrow(2, 31, "K3")] + [qrow(10 + i, 20 - i * 0.1) for i in range(20)]
        st, twenty, spares, line = REP.rank_t3(rows)
        self.assertEqual(st, "DONE")
        self.assertEqual([r["DECLARED_min"] for r in twenty[:2]], [40, 31])
        self.assertEqual(len(twenty), 20)
        self.assertEqual(len(spares), 3)
        self.assertIn("spares: 3 of 5", line)
        st, twenty, spares, line = REP.rank_t3(rows[:19])
        self.assertEqual(st, "NOT DONE")
        self.assertIn("the dbsc frame ran out", line)
    test_W7_rank_t3.__doc__ = card(
        "23 qualifying in K1/K2/K3: DONE, order by DECLARED, 'spares: 3 of 5'; 19: NOT DONE 'the dbsc frame ran out'",
        "direction filter or wrong order", "report.py direction rule", "near-miss list")


# --------------------------------------------------------------------------- W10-W13: read errors
class ReadErrors(unittest.TestCase):
    def test_W10_A_errors_unknown_then_retry(self):
        with World() as w:
            r = w.add(1, b=read(15.0), k3=K3_NO,
                      a={"contributors": {"status": 403, "url": "u", "n_humans": None},
                         "commits": {"last_commit": None, "urls": ["u"], "agent": [], "head_status": 404},
                         "closed": {"status": 502, "n": None, "url": "u", "route": "search"}})
            self.assertEqual(P.a_retry_todo(), [r])
            x = rows_by_repo()[r]
            self.assertEqual((x["humans"], x["last_commit"], x["closed_90d"]), ("unknown", "unknown", "unknown"))
            self.assertNotEqual(x["decision"], "fail")
            w.A[r]["retry"] = True
            self.assertEqual(P.a_retry_todo(), [])
            x = rows_by_repo()[r]
            self.assertTrue(x["decision"].startswith("unknown: read error"), x["decision"])
            self.assertIn("contributors 403", x["decision"])
    test_W10_A_errors_unknown_then_retry.__doc__ = card(
        "contributors 403, head commit 404, closed 502: cells unknown, retry entry, then 'unknown: read error ...'",
        "rule fail", "no read-error path", "spec text")

    def test_W10_reader_head_status(self):
        class C:
            def pages(self, path, params=None, **k):
                yield 1, [], 200, "u"

            def get(self, path, params=None):
                if path.endswith("/contributors"):
                    return 200, [], {}, "u"
                if path.startswith("search/"):
                    return 200, {"total_count": 3}, {}, "u"
                return 404, {"message": "x"}, {}, "u"
        with mock.patch.object(R, "fetch_tree", lambda c, r, s: ([], {"status": 200})):
            out = R.mode_a(C(), {"repo": "o/r", "sha": SHA, "default_branch": "main"}, "search")
        self.assertEqual(out["commits"]["head_status"], 404)
    test_W10_reader_head_status.__doc__ = card("head-commit read status recorded (cm.head_status)", "absent",
                                               "status not recorded", "other paths")

    def test_W11_commits_page2_error(self):
        A = {"tree": {"kept": []}, "commits": {"urls": ["u1", "u2"], "agent": [], "status": 502, "complete": False,
                                               "last_commit": {"sha": SHA, "date": "2026-11-28T00:00:00Z", "url": "u"}}}
        with mock.patch.object(RL, "raw_url", lambda *a: "x"):
            c = RL.agents("o/r", SHA, A)
        self.assertIsNone(c["pass"])
        self.assertIn("502", c["note"])
        prof = RL.professional({"owner_type": "Organization", "stars": 1, "url": "u"}, A,
                               now=RL.iso("2026-12-01T00:00:00Z"))
        self.assertTrue(prof["last_commit"]["pass"])
    test_W11_commits_page2_error.__doc__ = card(
        "commits page 2 = 502, no agent file: agents unknown; last_commit as read from page 1",
        "agents fail or last_commit changed", "cm.status ignored", "page-1 errors")

    def test_W12_B_errors(self):
        with World() as w:
            r0 = w.add(1, k3=K3_NO, b={"k3": K3_NO, "category": "K1", "runs": {
                "chosen_event": None, "n": 0, "events": [{"event": "push", "list_status": 500, "list_urls": ["u"],
                                                          "examined": [], "qualifying": []}]}})
            r1 = w.add(2, k3=K3_NO, b={"k3": K3_NO, "category": "K1", "runs": {
                "chosen_event": None, "n": 1, "events": [{"event": "push", "list_urls": ["u"], "qualifying": [{}],
                                                          "examined": [{"reason": "jobs not read"}]}]}})
            r4 = w.add(3, k3=K3_NO, b={"k3": K3_NO, "category": "K1", "runs": {
                "chosen_event": "push", "n": 4, "declared_min": 14.0, "runs": [{"api_url": "u", "label": None}],
                "events": [{"event": "push", "list_urls": ["u"], "qualifying": [{}] * 4,
                            "examined": [{"reason": "jobs not read"}]}]}})
            rows = rows_by_repo()
            self.assertEqual(rows[r0]["long"], "unknown")
            self.assertEqual(rows[r1]["long"], "unknown")
            self.assertIn("n < 5 after read error", rows[r4]["n_label"])
            self.assertEqual(sorted(e["repo"] for e in P.plan_b(50)[0]), sorted([r0, r1, r4]))
            self.assertTrue(all(e.get("retry") for e in P.plan_b(50)[0]))
    test_W12_B_errors.__doc__ = card(
        "runs list 500 n=0 and jobs not read n=1: long unknown; n=4 after a read error labelled; each re-requested once",
        "long fail, or unlabelled n=4", "evaluate() has no read-error path", "rows without errors")

    def test_W13_a0_and_k3_errors(self):
        with World() as w:
            r = w.add(1)
            w.A0["o/bad"] = {"repo": "o/bad", "status": 429, "url": "u", "_request": 30}
            w.hits.append("o/bad")
            todo = P.a0_todo()
            self.assertIn({"repo": "o/bad", "retry": True}, todo)
            self.assertNotIn(r, [e["repo"] for e in todo])
            w.A0["o/bad"]["retry"] = True
            self.assertEqual(P.a0_todo(), [])

        class C:
            def get(self, path, params=None):
                if "filename:" in params["q"]:
                    return 200, {"total_count": 1, "items": []}, {}, "u"
                return 502, {"message": "bad gateway"}, {}, "u"
        out = R.k3_check(C(), {"repo": "o/r", "sha": SHA, "test_workflow_file": WF}, "search")
        self.assertEqual((out["k3"], out["reason"]), ("unknown", "search error"))
        import k3session as KS
        tmp = tempfile.mkdtemp()
        try:
            json.dump({"k3": "unknown", "reason": "search error"}, open(os.path.join(tmp, "o__a.json"), "w"))
            json.dump({"k3": "unknown", "reason": "search error", "retried": True}, open(os.path.join(tmp, "o__b.json"), "w"))
            json.dump({"k3": "no"}, open(os.path.join(tmp, "o__c.json"), "w"))
            with mock.patch.object(KS, "OUT", tmp):
                self.assertEqual(KS.redo_errors(["o/a", "o/b", "o/c"]), ["o/a"])
        finally:
            shutil.rmtree(tmp)
    test_W13_a0_and_k3_errors.__doc__ = card(
        "A0 429 re-requested once (listed); K3 term 502 x4 with no hits = k3 unknown 'search error'; --redo-errors "
        "re-runs once", "silently absent; k3 = no", "prefiltered drops non-200 silently; k3_check sets 'no'",
        "grep fallback")


# --------------------------------------------------------------------------- W14, W15: time base, pays for CI
class TimePays(unittest.TestCase):
    def test_W14_time_base(self):
        with World() as w:
            r = w.add(1, b=read(15.0), k3=K3_NO,
                      a0={"read_at": "2026-12-20T00:00:00Z", "pushed_at": "2026-11-25T00:00:00Z"},
                      a={"read_at": "2026-12-20T00:00:00Z",
                         "commits": {"last_commit": {"sha": SHA, "date": "2026-11-15T00:00:00Z", "url": "u"},
                                     "urls": ["u"], "agent": []}})
            self.assertEqual([d["full_name"] for d in P.prefiltered()], [r])
            self.assertEqual(rows_by_repo()[r]["last_commit"], "fail")
    test_W14_time_base.__doc__ = card(
        "wave-2 A0 read_at 12-20, pushed_at 11-25: pre-filter pass; A last commit 11-15: last_commit fail",
        "reverse time result", "fixed NOW", "wave-1 rows keep 11-30")

    def test_W14_pays_for_ci_labels(self):
        import paysci as PC
        want = [("blacksmith-4vcpu-ubuntu-2404", None, ("yes", "third-party:blacksmith")),
                ("[self-hosted, linux]", None, ("yes", "self-hosted")),
                ("ubuntu-latest-8-cores", None, ("yes", "larger-or-self-hosted (custom label)")),
                ("${{ matrix.os }}", None, ("unknown", "expression")),
                ("${{ matrix.os }}", {"os": "[blacksmith-8vcpu-ubuntu-2204]"}, ("yes", "third-party:blacksmith")),
                ("ubuntu-latest", None, ("no", "github-hosted")),
                ('"runs-on=${{ github.run_id }}/runner=4cpu-linux-x64"', None, ("yes", "third-party:runs-on")),
                ("warp-ubuntu-latest-x64-4x", None, ("yes", "third-party:warp"))]
        for label, matrix, (val, kind) in want:
            text = wf(label, matrix)
            rp = Stub({WF: text})
            p = rp.pick("main")
            d = PC.pays_for_ci(rp, p)
            self.assertEqual((d["value"], d["kind"]), (val, kind), label)
            line = next(i for i, x in enumerate(text.splitlines(), 1) if "runs-on:" in x)
            self.assertEqual(d["evidence"], f"{Y.raw_url('o/r', SHA, WF)}#L{line}", label)
    test_W14_pays_for_ci_labels.__doc__ = card(
        "pays_for_ci: blacksmith = third-party, [self-hosted, linux] = self-hosted, ubuntu-latest-8-cores = larger, "
        "${{ matrix.os }} = unknown (literal matrix resolved), ubuntu-latest = github-hosted, runs-on.com and warp = "
        "third-party; evidence raw URL#L<runs-on line>", "wrong label or evidence", "no column",
        "GitHub larger vs self-hosted (static YAML cannot tell them apart)")

    def test_W15_pays_for_ci_is_information(self):
        with World() as w:
            paid = w.add(1, b=read(15.0), k3=K3_NO, pays="yes")
            free = w.add(2, b=read(15.0), k3=K3_NO, pays="no")
            rows = rows_by_repo()
            self.assertEqual((rows[paid]["decision"], rows[free]["decision"]), ("qualifies", "qualifies"))
            self.assertEqual((rows[paid]["pays_for_ci"], rows[free]["pays_for_ci"]), ("yes", "no"))
            self.assertEqual(rows[paid]["pays_for_ci_evidence"], "self-hosted x u#L7")
    test_W15_pays_for_ci_is_information.__doc__ = card(
        "founder 2026-12-01 (second message): pays_for_ci is information only: column with kind, label and evidence; "
        "decision unchanged", "decision changed or column missing", "no column", "who pays")

    def test_W16_company_product_rule(self):
        import rules as RL2
        org = {"owner_type": "Organization", "homepage": "https://acme.io", "url": "https://api.github.com/repos/o/r"}
        readme = "# Acme\n\nOpen source CRM.\n\nSee [pricing](https://acme.io/pricing) for Acme Cloud.\n"
        with mock.patch.object(RL2, "raw", lambda repo, sha, path: readme if path == "README.md" else None):
            c = RL2.company_product("o/r", SHA, ["README.md"], org, None)
            self.assertTrue(c["pass"])
            self.assertEqual(c["evidence"], Y.raw_url("o/r", SHA, "README.md") + "#L5")
            c = RL2.company_product("o/r", SHA, ["README.md"], dict(org, owner_type="User"), None)
            self.assertFalse(c["pass"])
        with mock.patch.object(RL2, "raw", lambda repo, sha, path: "# Acme\nA CRM.\n"):
            c = RL2.company_product("o/r", SHA, ["README.md"], org, None)
            self.assertIsNone(c["pass"])            # homepage present, not probed yet: unknown, never a fail
            c = RL2.company_product("o/r", SHA, ["README.md"], org,
                                    {"status": 200, "url": "https://acme.io", "pricing_status": 200,
                                     "pricing_url": "https://acme.io/pricing", "match": "Pricing", "line": 3,
                                     "pricing_match": "$29 / month"})
            self.assertTrue(c["pass"])
            self.assertEqual(c["evidence"], "https://acme.io/pricing")
            c = RL2.company_product("o/r", SHA, ["README.md"], dict(org, homepage=None), None)
            self.assertFalse(c["pass"])
        with World() as w:
            user = w.add(1, k3=K3_NO, a0={"owner_type": "User"})
            orgr = w.add(2, k3=K3_NO)
            self.assertEqual([e["repo"] for e in P.plan_b(50)[0]], [orgr])
            with mock.patch.object(RL, "company_product", lambda *a, **k: cell(False)):
                w.B[orgr] = dict(read(15.0), repo=orgr, sha=SHA)
                x = rows_by_repo()[orgr]
                self.assertEqual(x["decision"], "fail")
                self.assertIn("company_product", x["reason"])
        with mock.patch.object(RL2, "raw", lambda *a, **k: "# r\nnothing\n"):
            c = RL2.company_product("o/r", SHA, ["README.md"], org,
                                    {"url": "https://o.dev", "status": 200, "match": "/pricing",
                                     "pricing_url": "https://o.dev/pricing", "pricing_status": 404, "pricing_match": None})
            self.assertIsNone(c["pass"])
            self.assertIn("links /pricing", c["note"])
            c = RL2.company_product("o/r", SHA, ["README.md"], org,
                                    {"url": "https://o.dev", "status": 200, "match": "Pricing",
                                     "pricing_url": "https://o.dev/pricing", "pricing_status": 404, "pricing_match": None})
            self.assertTrue(c["pass"])
    test_W16_company_product_rule.__doc__ = card(
        "founder 2026-12-01: market rule = the app is a company's product: Organization owner AND a paid offer "
        "(README pricing/paid-plan text, evidence README#L<line>; else the homepage or its /pricing page read by the "
        "workflow); User owner = fail; homepage not probed = unknown; no README signal and no homepage = fail; a "
        "wave-2 User-owned row gets no K3 search and no B read", "a non-company row qualifies, or is read",
        "no company_product rule", "whether the offer is current or sells this app")


class Homepage(unittest.TestCase):
    def test_W17_mode_h(self):
        pages = {"https://acme.io": (200, "<html><a href='/pricing'>Pricing</a> Acme CRM</html>"),
                 "https://acme.io/pricing": (200, "<h1>Plans</h1><p>Team $29 / month</p>"),
                 "https://spa.io": (200, "<html>Welcome</html>"),
                 "https://spa.io/pricing": (200, "<html>Welcome</html>")}
        with mock.patch.object(R, "http_text", lambda u: pages.get(u.rstrip("/"), (404, ""))):
            out = R.mode_h({"repo": "o/r", "homepage": "https://acme.io/"})
            self.assertEqual((out["status"], out["match"], out["pricing_status"], out["pricing_match"]),
                             (200, "Pricing", 200, "$29 / month"))
            out = R.mode_h({"repo": "o/s", "homepage": "spa.io"})
            self.assertEqual((out["status"], out["match"], out["pricing_status"], out["pricing_match"]),
                             (200, None, 200, None))
        import rules as RL2
        self.assertFalse(RL2.company_product("o/s", SHA, [], {"owner_type": "Organization", "homepage": "spa.io"},
                                             out)["pass"])
    test_W17_mode_h.__doc__ = card(
        "reader mode H: homepage paid-offer text and /pricing page with a price signal; a catch-all /pricing (no "
        "price text) is no evidence -> company_product fail", "a catch-all page counts", "no mode H",
        "whether the price is for this app")



E2E_WF = """name: ci
on:
  push:
    branches: [main]
jobs:
  test:
    runs-on: ubuntu-latest
    services:
      postgres:
        image: postgres:16
    steps:
      - uses: actions/checkout@v4
      - run: npx jest
  e2e:
    name: E2E
    runs-on: ubuntu-latest
    strategy:
      matrix:
        shard: [1, 2, 3]
    steps:
      - run: npx playwright test --shard=${{ matrix.shard }}/3
  cypress:
    runs-on: ubuntu-latest
    steps:
      - uses: cypress-io/github-action@v6
  pw-serial:
    runs-on: ubuntu-latest
    steps:
      - run: npx playwright test
"""


class E2E(unittest.TestCase):
    def test_W18_e2e_jobs_and_minutes(self):
        import e2e as E
        rp = Stub({WF: E2E_WF, "playwright.config.ts": "export default defineConfig({\n  workers: process.env.CI ? 1 : undefined,\n});\n"})
        p = rp.pick("main")
        jobs = E.e2e_jobs(rp, p)
        got = {j["job_id"]: (j["tool"], j["parallel"]) for j in jobs}
        self.assertEqual(got, {"e2e": ("playwright", "parallel"), "cypress": ("cypress", "serial"),
                               "pw-serial": ("playwright", "serial")})
        self.assertNotIn("test", got)
        e2e_rx = [j["regex"] for j in jobs]
        import re as _re
        self.assertTrue(_re.fullmatch(e2e_rx[0], "E2E (1)") and _re.fullmatch(e2e_rx[0], "E2E (3)"))

        class C:
            def pages(self, path, params=None, max_pages=None, key=None):
                if path.endswith("/runs"):
                    yield 1, [{"id": i, "created_at": "2099-01-01T00:00:00Z", "status": "completed", "conclusion": "success",
                               "head_sha": "x", "html_url": "u"} for i in range(5)], 200, "u"
                else:
                    yield 1, [{"name": "test", "conclusion": "success", "started_at": "2099-01-01T00:00:00Z",
                               "completed_at": "2099-01-01T00:12:00Z"},
                              {"name": "E2E (1)", "conclusion": "success", "started_at": "2099-01-01T00:00:00Z",
                               "completed_at": "2099-01-01T00:10:00Z"},
                              {"name": "E2E (2)", "conclusion": "success", "started_at": "2099-01-01T00:01:00Z",
                               "completed_at": "2099-01-01T00:09:00Z"}], 200, "u"
        e = {"repo": "o/r", "default_branch": "main", "workflow_file": "ci.yml", "test_job_names": ["test"],
             "events": [{"event": "push"}], "e2e_job_names": e2e_rx}
        with mock.patch.object(R, "D90", R.iso("2000-01-01T00:00:00Z")):
            out = R.runs_b(C(), e)
        self.assertEqual(out["declared_min"], 12.0)
        self.assertEqual((out["e2e"]["sum_min"], out["e2e"]["wall_min"], out["e2e"]["n"]), (18.0, 10.0, 5))
    test_W18_e2e_jobs_and_minutes.__doc__ = card(
        "founder 2026-12-01 item 4: e2e jobs of the test workflow (playwright/cypress/e2e name), parallel when sharded "
        "or by default Playwright workers, serial for Cypress or workers 1 on CI; minutes = DECLARED median over the "
        "same qualifying runs (job sum 18, wall 10)", "e2e job missed, test job counted as e2e, or wrong minutes",
        "no e2e record", "e2e jobs in other workflows; Playwright default worker count on the runner")


class E2EOther(unittest.TestCase):
    def test_W19_e2e_other_workflow_minutes(self):
        e = P.e_entry("o/r", {"jobs": [{"file": ".github/workflows/ci.yml", "regex": "e2e( \\(.*\\))?"}],
                              "other_workflows": [{"file": ".github/workflows/pw.yml", "regex": "Playwright( \\(.*\\))?"},
                                                  {"file": ".github/workflows/pw.yml", "regex": "Cypress( \\(.*\\))?"}]},
                      "main", "pull_request", test_measured=True)
        self.assertEqual([w["file"] for w in e["workflows"]], ["pw.yml"])
        self.assertEqual(e["workflows"][0]["job_names"], ["Playwright( \\(.*\\))?", "Cypress( \\(.*\\))?"])
        self.assertEqual([x["event"] for x in e["workflows"][0]["events"]], ["pull_request", "push", "merge_group"])
        e2 = P.e_entry("o/r", {"jobs": [{"file": ".github/workflows/ci.yml", "regex": "e2e"}], "other_workflows": []},
                       "main", "push", test_measured=False)
        self.assertEqual([w["file"] for w in e2["workflows"]], ["ci.yml"])

        class C:
            def pages(self, path, params=None, max_pages=None, key=None):
                if path.endswith("/runs"):
                    yield 1, [{"id": i, "created_at": "2099-01-01T00:00:00Z", "status": "completed", "conclusion": "success",
                               "head_sha": "x", "html_url": "u", "pull_requests": [{"base": {"ref": "main"}}]}
                              for i in range(5)], 200, "u"
                else:
                    yield 1, [{"name": "Playwright (1)", "conclusion": "success", "started_at": "2099-01-01T00:00:00Z",
                               "completed_at": "2099-01-01T00:20:00Z"},
                              {"name": "Cypress", "conclusion": "success", "started_at": "2099-01-01T00:00:00Z",
                               "completed_at": "2099-01-01T00:15:00Z"}], 200, "u"
        with mock.patch.object(R, "D90", R.iso("2000-01-01T00:00:00Z")):
            out = R.mode_e(C(), e)
        w = out["workflows"][0]
        self.assertEqual((w["file"], w["runs"]["declared_min"], w["runs"]["n"], w["runs"]["chosen_event"]),
                         ("pw.yml", 35.0, 5, "pull_request"))
        self.assertEqual(R.CAPS["E"], 50)
    test_W19_e2e_other_workflow_minutes.__doc__ = card(
        "coordinator e2e addition: e2e jobs in other push/PR workflows (and the test workflow's, when its B read "
        "predates e2e support) are measured from that workflow's own runs, same method and n, unit event first",
        "other-workflow e2e never measured or measured with a different method", "no mode E / e_entry",
        "e2e workflows triggered only by schedule or dispatch")


class Branches(unittest.TestCase):
    def test_W20_branch_filter_non_string(self):
        for br in ("[2.0, main]", "main"):
            rp = Stub({WF: E2E_WF.replace("branches: [main]", f"branches: {br}")})
            p = rp.pick("main")
            self.assertEqual(p["workflow_path"], WF)
            self.assertEqual([e["event"] for e in p["events"]][:1], ["push"])
    test_W20_branch_filter_non_string.__doc__ = card(
        "push branch filters written as YAML numbers (`[2.0, main]`) or a single string (`main`) are read as branch "
        "names (datamade/django-councilmatic crashed the pick)", "pick crashes or drops the push event",
        "`'*' in 2.0` TypeError; a string filter iterated by character", "branch-ignore filters")


def wf2(name, run, cwd=None, paths=None, job="test"):
    l = [f"name: {name}", "on:", "  push:", "    branches: [main]"]
    if paths:
        l += ["    paths:"] + [f"      - '{x}'" for x in paths]
    l += ["jobs:", f"  {job}:", "    runs-on: ubuntu-latest"]
    if cwd:
        l += ["    defaults:", "      run:", f"        working-directory: {cwd}"]
    l += ["    services:", "      postgres:", "        image: postgres:16", "    steps:",
          "      - uses: actions/checkout@v4", f"      - run: {run}"]
    return "\n".join(l) + "\n"


class SizeSlices(unittest.TestCase):
    def test_W23_slices_split_until_each_is_under_the_cap(self):
        """Source q8: a size range whose total is above 1,000 is split in two until every slice is <= 1,000."""
        import search_sliced as SS
        dens = lambda lo, hi: (hi - lo + 1) // 10          # 1 result per 10 bytes of size range
        out = SS.slices(dens, 0, 40000)
        self.assertTrue(all(t <= SS.CAP for _, _, t in out))
        self.assertEqual(out[0][0], 0)
        self.assertEqual(out[-1][1], 40000)
        self.assertTrue(all(a[1] + 1 == b[0] for a, b in zip(out, out[1:])))   # contiguous, no overlap
        self.assertEqual(SS.slices(lambda lo, hi: 5000, 7, 7), [(7, 7, 5000)])  # one size: cannot split, kept

    def test_W23b_slice_log_is_not_read_as_hits(self):
        """The q8 slice log must not match the hits glob (q*.jsonl): hits_repos would read it as hit lines."""
        import fnmatch
        import search_sliced as SS
        self.assertFalse(fnmatch.fnmatch(os.path.basename(SS.SLICES), "q*.jsonl"))
        self.assertTrue(fnmatch.fnmatch(os.path.basename(SS.HITS), "q*.jsonl"))


class TreeReadError(unittest.TestCase):
    def test_W22_a_tree_read_error_does_not_stop_plan_b(self):
        """A row whose A tree read failed (404) can never be picked; plan_b skips it instead of stopping there."""
        with World() as w:
            bad = w.add(1, k3=K3_NO, a={"tree": {"status": 404, "url": "u", "message": "Not Found"}})
            del w.picks[bad]
            ok = w.add(2, k3=K3_NO)
            self.assertEqual([e["repo"] for e in P.plan_b(50)[0]], [ok])
        with World() as w:
            nopick = w.add(1, k3=K3_NO)       # tree read fine, not picked yet: the plan still stops (star order)
            del w.picks[nopick]
            w.add(2, k3=K3_NO)
            self.assertEqual(P.plan_b(50)[0], [])


class LibraryJob(unittest.TestCase):
    """Amendment W2-A1 (coordinator, founder-approved): the job that counts tests the application itself."""

    def test_W21_library_job_does_not_count(self):
        app = wf2("app", "npx jest tests")
        # langwatch shape: an SDK workflow sorts before the app workflow and its job runs in sdks/python
        rp = Stub({".github/workflows/a-python-ci.yml": wf2("py", "npx jest", cwd="sdks/python"),
                   ".github/workflows/b-sdk-ci.yml": wf2("sdk", "npx jest"),
                   ".github/workflows/server-ci.yml": app})
        p = rp.pick("main")
        self.assertEqual(p["workflow_file"], "server-ci.yml")
        self.assertTrue(any("sdks/python" in x for x in p["library_skipped"]))
        self.assertTrue(any("b-sdk-ci.yml names" in x for x in p["library_skipped"]))
        # paths filter on a client package; test command targets an sdk dir; job id names the client
        for files in ({".github/workflows/a.yml": wf2("a", "npx jest", paths=["packages/js-client/**"])},
                      {".github/workflows/a.yml": wf2("a", "npx jest sdk/tests")},
                      {".github/workflows/a.yml": wf2("a", "npx jest", job="client-sdk-tests")}):
            p = Stub(files).pick("main")
            self.assertTrue(p.get("none"), files)
            self.assertIn("only a library job", p.get("library_only", ""))
        # the app's own server package in a monorepo still counts
        p = Stub({".github/workflows/a.yml": wf2("a", "npx vitest", cwd="packages/server")}).pick("main")
        self.assertEqual(p["workflow_file"], "a.yml")
        self.assertEqual(p.get("library_skipped"), [])
        self.assertEqual(P.pick_fail_reason({"none": True, "library_only": "only a library job: x"}),
                         "only a library job: x")
        # Correction W2-A1b: an SDK/client job counts when the job starts the app's backend (langwatch shape)
        sdk = wf2("sdk", "npx jest", cwd="sdks/python") + (
            "      - run: |\n          pnpm --filter @app/api start > /tmp/server.log 2>&1 &\n"
            "          timeout 60 bash -c 'until curl -f http://localhost:5560/health; do sleep 1; done'\n")
        p = Stub({".github/workflows/a-python-ci.yml": sdk}).pick("main")
        self.assertEqual(p["workflow_file"], "a-python-ci.yml")
        self.assertIn("pnpm --filter @app/api start", p["jobs"][0]["backend_start"])
        self.assertIn("sdks/python", p["jobs"][0]["app_test"])
        # every counted job records its test target and the backend step or its absence
        p = Stub({".github/workflows/a.yml": wf2("a", "npx jest tests")}).pick("main")
        self.assertIsNone(p["jobs"][0]["backend_start"])
        self.assertIn("npx jest tests", p["jobs"][0]["app_test"])
        p = Stub({".github/workflows/a.yml": wf2("a", "npx jest", cwd="sdks/python")}).pick("main")
        self.assertIn("no step starts the app backend", p["library_only"])
    test_W21_library_job_does_not_count.__doc__ = card(
        "Amendment W2-A1 with Correction W2-A1b: a job that tests a library/SDK/client package of the repo (working "
        "directory, paths filter, test command or job name targets it) and starts no app backend is not the counted job; "
        "the app's backend job is picked instead, and a repo with only such jobs fails `runner` with reason \"only a library "
        "job\"; an SDK/client job that starts the app's backend in the job counts; every job records its test target and "
        "the backend step or its absence",
        "an SDK/client job that starts no backend stays the picked job, a library-only repo qualifies, or an SDK job that "
        "starts the app backend (langwatch sdk-python-ci.yml) is dropped",
        "the pick had no library check (no `library_skipped`/`library_only`, no `pipeline.pick_fail_reason`); after "
        "W2-A1 and before W2-A1b, an SDK job that starts the backend was skipped and no `backend_start`/`app_test` existed",
        "library dirs not named sdk/client/libs/library (a bare `lib/` is app code in many repos and is not read as a library)")


class NodeFirst(unittest.TestCase):
    """Priority amendment (coordinator 2026-12-03): the first version is Node only; Vitest and node:test rows first."""

    def test_W24_plan_b_runner_filter_skips_other_runners(self):
        with World() as w:
            py = w.add(1, runner="pytest")          # no K3 yet: without the filter the plan stops here
            vt = w.add(2, k3=K3_NO, runner="vitest")
            nt = w.add(3, k3=K3_NO, runner="node:test")
            w.add(4, k3=K3_NO, runner="jest")
            ent, todo = P.plan_b(50, runners={"vitest", "node:test"})[:2]
            self.assertEqual([e["repo"] for e in ent], [vt, nt])
            self.assertEqual(todo, [])
            self.assertEqual(P.plan_b(50)[1], [py])  # unchanged without the filter


class WorkflowTiming(unittest.TestCase):
    """Coordinator one-off read (2026-12-03): last N successful runs of one workflow, a named job's median and the
    workflow wall median (first job start to last job end), DECLARED, with run URLs (reader mode W)."""

    def test_W25_mode_w_job_and_wall_medians(self):
        runs = [{"id": i, "html_url": f"h{i}", "created_at": "2026-12-01T00:00:00Z"} for i in (1, 2, 3)]
        jobs = {1: [("API tests (1/4)", 0, 600), ("lint", 0, 60), ("deploy", 600, 900)],
                2: [("API tests (1/4)", 0, 300), ("lint", 10, 70)],
                3: [("API tests (1/4)", 0, 420), ("lint", 0, 30)]}

        def ts(s):
            return f"2026-12-01T00:{s // 60:02d}:{s % 60:02d}Z"

        class C:
            def pages(self, path, params=None, **k):
                if path.endswith("/jobs"):
                    rid = int(path.split("/runs/")[1].split("/")[0])
                    yield 1, [{"name": n, "started_at": ts(a), "completed_at": ts(b), "conclusion": "success",
                               "html_url": "j"} for n, a, b in jobs[rid]], 200, "uj"
                else:
                    assert params["status"] == "success" and params["branch"] == "main"
                    yield 1, runs, 200, "ul"
        out = R.mode_w(C(), {"repo": "o/r", "workflow_file": "ci.yml", "branch": "main",
                             "job_name": "API tests (1/4)", "n": 10})
        self.assertEqual(out["job_median_min"], 7.0)
        self.assertEqual(out["wall_median_min"], 7.0)
        self.assertEqual([x["html_url"] for x in out["runs"]], ["h1", "h2", "h3"])
        self.assertEqual(out["label"], "DECLARED")
        self.assertEqual(R.CAPS["W"], 5)


class NodeFirstSearch(unittest.TestCase):
    def test_W24b_sliced_search_runs_node_terms_first(self):
        """W2-4 Node first: the q8 sliced search reads the Vitest and node:test terms before jest and pytest."""
        import search_sliced as Q
        self.assertEqual(Q.TERMS[:2], ["vitest", '"node --test"'])
        self.assertEqual(Q.TERMS[-1], "jest")
        self.assertNotIn("pytest", Q.TERMS)  # W2-9


class WorkflowShards(unittest.TestCase):
    """T3 extension (coordinator, founder 2026-12-03): sharded serial suites; mode W with job_regex reads every shard."""

    def test_W26_mode_w_job_regex_sums_shards_and_skips_runs_without_them(self):
        runs = [{"id": i, "html_url": f"h{i}", "created_at": "2026-12-01T00:00:00Z"} for i in (1, 2, 3, 4)]
        S = "server-integration-test / server-integration-test ({})"
        jobs = {1: [(S.format(1), 0, 600, "success"), (S.format(2), 0, 300, "success"), ("lint", 0, 60, "success")],
                2: [(S.format(1), 0, 0, "skipped"), ("lint", 0, 60, "success")],          # suite skipped: not counted
                3: [(S.format(1), 0, 420, "success"), (S.format(2), 60, 540, "success")],
                4: [(S.format(1), 0, 120, "success")]}

        def ts(s):
            return f"2026-12-01T00:{s // 60:02d}:{s % 60:02d}Z"

        class C:
            def pages(self, path, params=None, **k):
                if path.endswith("/jobs"):
                    rid = int(path.split("/runs/")[1].split("/")[0])
                    yield 1, [{"name": n, "started_at": ts(a), "completed_at": ts(b), "conclusion": c}
                              for n, a, b, c in jobs[rid]], 200, "uj"
                else:
                    assert params == {"status": "success", "event": "merge_group", "per_page": 100}, params
                    yield 1, runs, 200, "ul"
        out = R.mode_w(C(), {"repo": "o/r", "workflow_file": "ci.yml", "event": "merge_group",
                             "job_regex": r"^server-integration-test / server-integration-test \(\d+\)$", "n": 2})
        self.assertEqual([x["id"] for x in out["runs"]], [1, 3])     # run 2 had no successful shard; n=2 stops
        self.assertEqual(out["runs"][0]["shards"], 2)
        self.assertEqual(out["sum_median_min"], 15.0)    # all shards summed per run: 900 s and 900 s
        self.assertEqual(out["max_median_min"], 9.0)     # longest shard per run: 600 s and 480 s
        self.assertEqual(out["shard_median_min"], 7.5)   # every shard: 600, 300, 420, 480 s
        self.assertEqual(out["wall_median_min"], 9.5)    # first job start to last job end: 600 s and 540 s


class T3Section(unittest.TestCase):
    def test_W27_report_includes_t3_section(self):
        """REPORT.md carries the T3 extension (T3.md, built by t3.py) when it exists, as its own section."""
        import report as RP
        d = tempfile.mkdtemp(prefix="t20-t3-")
        try:
            self.assertEqual(RP.t3_section(d), [])
            open(os.path.join(d, "T3.md"), "w").write("# T3 extension\n\n| a |\n")
            self.assertEqual(RP.t3_section(d), ["", "# T3 extension", "", "| a |"])
        finally:
            shutil.rmtree(d, ignore_errors=True)


class OffTarget(unittest.TestCase):
    """W2-9 founder D2 = A (2026-12-04): the product's runners are Vitest, node:test and Jest; pytest jobs are off-target."""

    def test_W29_pytest_job_is_not_picked(self):
        import test_n1 as N
        _, p = N.pick({N.WF: N.workflow("pytest -x tests/")})
        self.assertIsNone(p)

    def test_W29_jest_job_is_picked_next_to_a_pytest_job(self):
        import test_n1 as N
        wf = N.workflow("pytest -x tests/")
        js = N.workflow("npx jest --runInBand").replace("name: ci", "name: js")
        _, p = N.pick({N.WF: wf, ".github/workflows/js.yml": js})
        self.assertEqual(p["runner"], "jest")


class OffTargetList(unittest.TestCase):
    def test_W29b_offtarget_repos_leave_the_pool(self):
        """W2-9: a repo removed as off-target (offtarget.json) is skipped by prefiltered (so by evaluate and plan_b)."""
        with World() as w:
            py = w.add(1, k3=K3_NO)
            js = w.add(2, k3=K3_NO)
            f = os.path.join(w.tmp, "offtarget.json")
            json.dump({"repos": [py]}, open(f, "w"))
            with mock.patch.object(P, "OFFTARGET", f, create=True):
                self.assertEqual([d["full_name"] for d in P.prefiltered()], [js])
                self.assertEqual([e["repo"] for e in P.plan_b(50)[0]], [js])


class ZeroPrice(unittest.TestCase):
    def test_W210_a_zero_price_is_no_paid_offer(self):
        """W2-10: a /pricing page whose only price is zero ('$ 0', steel-so/steel) is no paid-offer evidence."""
        import rules as RL2
        org = {"owner_type": "Organization", "homepage": "https://x.io", "url": "https://api.github.com/repos/o/r"}
        with mock.patch.object(RL2, "raw", lambda repo, sha, path: "# X\nA tool.\n"):
            c = RL2.company_product("o/r", SHA, ["README.md"], org,
                                    {"status": 200, "url": "https://x.io", "pricing_status": 200, "match": None,
                                     "pricing_url": "https://x.io/pricing", "pricing_match": "$ 0"})
            self.assertIsNot(c["pass"], True, c)
            c = RL2.company_product("o/r", SHA, ["README.md"], org,
                                    {"status": 200, "url": "https://x.io", "pricing_status": 200, "match": None,
                                     "pricing_url": "https://x.io/pricing", "pricing_match": "\u20ac1"})
            self.assertTrue(c["pass"])


class StepTimes(unittest.TestCase):
    """Coordinator order 20261204-target20-steps (A3): reader mode S keeps each job's steps[] with both timestamps."""

    def test_W211_mode_s_keeps_steps(self):
        def ts(x):
            return f"2026-12-01T00:{x // 60:02d}:{x % 60:02d}Z"

        def step(n, name, a, b):
            return {"number": n, "name": name, "status": "completed", "conclusion": "success",
                    "started_at": ts(a), "completed_at": ts(b)}
        jobs = [{"name": "API tests (1/4)", "html_url": "j1", "started_at": ts(0), "completed_at": ts(400),
                 "conclusion": "success", "steps": [step(1, "Set up job", 0, 10), step(2, "Run tests", 10, 398)]},
                {"name": "lint", "html_url": "j2", "started_at": ts(0), "completed_at": ts(60), "steps": []}]

        class C:
            def pages(self, path, params=None, **k):
                assert path == "repos/o/r/actions/runs/7/jobs", path
                yield 1, jobs, 200, "uj"
        out = R.mode_s(C(), {"repo": "o/r", "run_ids": [7], "job_regex": r"^API tests \(1/4\)$"})
        run = out["runs"][0]
        self.assertEqual(run["run_url"], "https://github.com/o/r/actions/runs/7")
        j = run["jobs"][0]
        self.assertEqual((j["name"], j["matrix"], j["job_s"]), ("API tests (1/4)", "1/4", 400.0))
        self.assertEqual([(s["name"], s["dur_s"]) for s in j["steps"]], [("Set up job", 10.0), ("Run tests", 388.0)])
        self.assertEqual(j["steps_sum_s"], 398.0)
        self.assertTrue(j["steps_within_5pct"])
        self.assertEqual(out["job_median_s"], 400.0)
        self.assertEqual(R.CAPS["S"], 10)


if __name__ == "__main__":
    unittest.main(verbosity=2)
