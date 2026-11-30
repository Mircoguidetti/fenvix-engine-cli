"""Inventory row 20 (spec 20261130-python-step2 Part C): ``remote_cache.RemoteCache.push`` sends the entries' data
inputs as the store writes them on disk, i.e. chunk-group addresses ("g..."), not the ``(path key, dependency)``
pairs the proof checks; a reader cannot rebuild any pulled entry. The push must expand every group through the
store's own ``groups`` and ``chunks`` tables (as the Node push does) and leave out, counted, an entry that does not
resolve (fail closed).

Found while writing these tests (MEASURED on 028dfbf6, this container): ``remote_cache.py`` is imported by nothing
on release-1 (``--det-cache=http://...`` is taken as a local directory named ``http:``; the client's own end-to-end
tests in tests/test_shared_cache.py are skipped "not yet ported onto the Rust proof cache"). The live Python shared
cache is the Rust P4 store (``--det-cache-shared DIR``, crates/detpy-core/src/shared.rs), which builds its documents
from the in-memory entries and already reuses entries recorded with chunk groups. The P4 tests below guard that.

Cards (spec rule 1):

* test_p4_second_checkout_reuses_all_20_entries_recorded_with_chunk_groups
  protects=a clean checkout with an empty local cache reuses, with proof, the 20 results machine 1 shared, all
  recorded with chunk-group data on disk; fails_when=fewer than 20 are adopted, or a reused result differs from its
  fresh run (--det-cache-verify=1.0 runs all 20 and compares); serial and -n 2 (the xdist controller pushes and
  pulls); no_claim=the HTTP form, speed, signed entries, mixing serial and -n entries.
* test_p4_changed_data_file_is_not_reused_from_the_shared_store
  protects=the shared entries' data pairs are still checked: a changed data file makes its test run, and every
  outcome on machine 2 equals a fresh run without the cache; fails_when=a changed input is reused from the shared
  store; no_claim=how many unaffected tests are reused (the carried-set rule decides), directory listings, env.
* test_p4_entry_without_its_side_document_is_not_reused
  protects=fail closed: an adopted entry whose side document (the import-effects, placement and code-prefix values it
  was recorded after) is missing is not reused; fails_when=it is reused on the reader's own or stale side values;
  no_claim=a forged side document (same trust model as a forged entry: write tokens only for trusted jobs).
* test_push_to_the_local_service_sends_pairs_and_skips_unresolved_entries
  protects=RemoteCache.push against a real local cache service sends the expanded pairs and leaves out an
  unresolvable entry (push_entries_unresolved=1); fails_when=a pushed entry document carries "g..." addresses, or
  the broken entry is filed under its lookup key; no_claim=the pull side end to end (the client is not wired).
* test_push_expands_group_addresses_into_pairs
  protects=_Docs.entry turns every "g..." address into its chunks' pairs, in order, and leaves plain pairs alone;
  fails_when=an entry document still carries a group or chunk address, or the order changes;
  no_claim=the Rust store format (crates/detpy-core/src/datachunks.rs tests cover it).
* test_entry_with_an_unresolvable_group_is_not_pushed
  protects=a missing group or chunk raises Unresolved (fail closed); fails_when=the raw address is passed through;
  no_claim=what an older client's malformed document does on pull (it fails to inject: no reuse).
"""
from __future__ import annotations

import json
import os
import shutil
import sys

import pytest

from detpy import cache_service as cs
from detpy import remote_cache as rc

pytestmark = pytest.mark.skipif(sys.version_info < (3, 12), reason="--det-cache needs sys.monitoring")

N = 20


@pytest.fixture
def service(tmp_path):
    svc = cs.Service(str(tmp_path / "svc"), port=0, quiet=True)
    svc.start_thread()
    token = cs.Tokens.add(os.path.join(svc.data, "tokens.json"), "org-a")
    yield svc, token
    svc.shutdown()


def project_files() -> dict[str, str]:
    """20 tests, each reading its own data file and a shared one: every entry has data inputs, so on disk every
    entry lists chunk-group addresses."""
    files = {"data/shared.txt": "shared\n"}
    for i in range(N):
        files[f"data/d{i:02d}.txt"] = f"{i}\n"
        files[f"test_t{i:02d}.py"] = (
            "import pathlib\n\n"
            f"def test_t{i:02d}():\n"
            "    assert pathlib.Path('data/shared.txt').read_text() == 'shared\\n'\n"
            f"    assert int(pathlib.Path('data/d{i:02d}.txt').read_text()) == {i}\n")
    return files


def write(root, files):
    for name, text in files.items():
        p = root / name
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(text)


def run_p4(root, cache, shared, outcomes, *extra):
    """One job on one machine with the live Python shared store (P4, ``--det-cache-shared DIR``): its own local
    cache directory, the shared directory every machine sees."""
    import subprocess

    if os.path.exists(outcomes):
        os.unlink(outcomes)
    r = subprocess.run([sys.executable, "-m", "pytest", "-q", "--det", f"--det-cache={cache}",
                        f"--det-cache-shared={shared}", f"--det-outcomes={outcomes}", "-p", "no:cacheprovider",
                        *extra], cwd=root, capture_output=True, text=True, timeout=600)
    with open(outcomes) as fh:
        return r, json.load(fh)


@pytest.mark.parametrize("par", [[], ["-n", "2"]], ids=["serial", "xdist"])
def test_p4_second_checkout_reuses_all_20_entries_recorded_with_chunk_groups(tmp_path, par):
    files = project_files()
    m1, m2, shared = tmp_path / "m1", tmp_path / "m2", tmp_path / "shared"
    write(m1, files)
    write(m2, files)  # machine 2's clean checkout of the same commit
    r1, o1 = run_p4(m1, tmp_path / "c1", shared, tmp_path / "o1.json", *par)
    assert r1.returncode == 0, r1.stdout + r1.stderr
    # every entry of machine 1's store lists chunk-group addresses on disk (the shape row 20 is about)
    with open(tmp_path / "c1" / "proof-cache.json") as fh:
        store = json.load(fh)
    assert len(store["tests"]) == N
    assert all(e["data"] and all(isinstance(a, str) and a.startswith("g") for a in e["data"])
               for e in store["tests"].values())
    # machine 2 (empty local cache), no audit: the 20 results come from the shared store, none runs
    r2, o2 = run_p4(m2, tmp_path / "c2", shared, tmp_path / "o2.json", *par)
    assert r2.returncode == 0, r2.stdout + r2.stderr
    assert "20 adopted after the check" in r2.stdout, r2.stdout
    assert o2["cache"]["reused"] == N, o2["cache"]
    # machine 3 (empty local cache), every reusable test also run fresh and compared: 0 wrong reuses
    r3, o3 = run_p4(m2, tmp_path / "c3", shared, tmp_path / "o3.json", "--det-cache-verify=1.0", *par)
    assert r3.returncode == 0, r3.stdout + r3.stderr
    assert "verified 20 reusable result(s) by running them: 0 mismatch(es)" in r3.stdout, r3.stdout


def test_p4_changed_data_file_is_not_reused_from_the_shared_store(tmp_path):
    files = project_files()
    m1, m2, shared = tmp_path / "m1", tmp_path / "m2", tmp_path / "shared"
    write(m1, files)
    files["data/d03.txt"] = "33\n"
    write(m2, files)
    run_p4(m1, tmp_path / "c1", shared, tmp_path / "o1.json")
    r2, o2 = run_p4(m2, tmp_path / "c2", shared, tmp_path / "o2.json")
    assert o2["outcomes"]["test_t03.py::test_t03"] == "failed"
    # how many others run is the carried-set rule's business (a serial session carries d03's read into every
    # later test, and their predecessors run with them); what matters here: every outcome equals a fresh run
    import subprocess

    fresh = tmp_path / "fresh.json"
    subprocess.run([sys.executable, "-m", "pytest", "-q", "--det", f"--det-outcomes={fresh}", "-p", "no:cacheprovider"],
                   cwd=m2, capture_output=True, text=True, timeout=600)
    with open(fresh) as fh:
        assert o2["outcomes"] == json.load(fh)["outcomes"]


def test_p4_entry_without_its_side_document_is_not_reused(tmp_path):
    files = project_files()
    m1, m2, shared = tmp_path / "m1", tmp_path / "m2", tmp_path / "shared"
    write(m1, files)
    write(m2, files)
    run_p4(m1, tmp_path / "c1", shared, tmp_path / "o1.json")
    shutil.rmtree(shared / "side", ignore_errors=True)  # an older pusher, or a partial upload
    r2, o2 = run_p4(m2, tmp_path / "c2", shared, tmp_path / "o2.json")
    assert r2.returncode == 0, r2.stdout + r2.stderr
    assert o2["cache"]["reused"] == 0, o2["cache"]


def test_push_to_the_local_service_sends_pairs_and_skips_unresolved_entries(service, tmp_path):
    """remote_cache.RemoteCache.push against a real local service (docs/SHARED-CACHE.md), from a store in the
    on-disk format: the resolvable entry arrives with its data pairs, the unresolvable one is not sent."""
    from types import SimpleNamespace

    svc, token = service
    store = _store_with_groups()
    store["version"] = 2
    broken = dict(store["tests"]["test_a.py::t"], data=["gMissing"])
    store["tests"]["test_a.py::u"] = broken
    local = tmp_path / "mirror"
    local.mkdir()
    (local / "proof-cache.json").write_text(json.dumps(store))
    client = rc.RemoteCache(f"{svc.url}/org-a/unit", token, str(local))
    client.pc = SimpleNamespace(receipts_path=str(tmp_path / "no-receipts.jsonl"), run_id="r1")
    client.push()
    rep = client.report()
    assert rep["error"] is None, rep
    assert rep["push_entries_unresolved"] == 1 and rep["push_entry_docs_new"] == 1, rep
    key = rc.lookup_key("test_a.py::t", "c", "rt", None)
    found = rc.Http(svc.url, token, retries=0).call("POST", "/v1/ns/org-a%2Funit/lookup", {"keys": [key]})["found"]
    (did,) = found[key]
    doc = rc.Http(svc.url, token, retries=0).call("POST", "/v1/blobs/get", {"ids": [did]})["docs"][did]
    assert doc["entry"]["data"] == [["f:a.txt", "h1"], ["f:b.txt", "h2"], ["e:HOME", "x"], ["f:c.txt", "h3"]]
    key_u = rc.lookup_key("test_a.py::u", "c", "rt", None)
    assert rc.Http(svc.url, token, retries=0).call("POST", "/v1/ns/org-a%2Funit/lookup",
                                                   {"keys": [key_u]})["found"] == {}


# -- units ------------------------------------------------------------------------------------------------------------
def _store_with_groups():
    chunks = {"c1": [["f:a.txt", "h1"], ["f:b.txt", "h2"]], "c2": [["e:HOME", "x"]], "c3": [["f:c.txt", "h3"]]}
    groups = {"gA": ["c1", "c2"], "gB": ["c3"]}
    entry = {"outcome": "passed", "report": None, "fingerprint": "fp", "duration": 0.1, "run": "r", "config": "c",
             "runtime": "rt", "epoch": None, "env": [], "data": ["gA", "gB"], "content": 0, "skeleton": 0,
             "hooks": 0, "units": [], "key": "k"}
    return {"files": [{"path": "test_a.py", "content": "x", "skeleton": "y", "hooks": "z"}], "sets": [[0]],
            "chunks": chunks, "groups": groups, "tests": {"test_a.py::t": entry}}


def test_push_expands_group_addresses_into_pairs():
    store = _store_with_groups()
    doc = rc._Docs(store).entry("test_a.py::t", store["tests"]["test_a.py::t"])
    assert doc["entry"]["data"] == [["f:a.txt", "h1"], ["f:b.txt", "h2"], ["e:HOME", "x"], ["f:c.txt", "h3"]]
    # an entry stored with plain pairs (no groups) is unchanged
    store2 = _store_with_groups()
    store2["tests"]["test_a.py::t"]["data"] = [["f:a.txt", "h1"]]
    doc2 = rc._Docs(store2).entry("test_a.py::t", store2["tests"]["test_a.py::t"])
    assert doc2["entry"]["data"] == [["f:a.txt", "h1"]]


def test_entry_with_an_unresolvable_group_is_not_pushed():
    store = _store_with_groups()
    del store["chunks"]["c3"]
    with pytest.raises(rc.Unresolved):
        rc._Docs(store).entry("test_a.py::t", store["tests"]["test_a.py::t"])
    store = _store_with_groups()
    store["tests"]["test_a.py::t"]["data"] = ["gMissing"]
    with pytest.raises(rc.Unresolved):
        rc._Docs(store).entry("test_a.py::t", store["tests"]["test_a.py::t"])
