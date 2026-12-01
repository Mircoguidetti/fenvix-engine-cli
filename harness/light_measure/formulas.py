"""light-measure formulas (pure functions; spec sections "Formulas", "Failure rules", L3b, L4b).

Every value returned is a dict {"value": float|None, "label": "MEASURED|ESTIMATED|DECLARED|UNKNOWN",
"why": str} built by lab(). Nothing here reads files or the clock.
"""
import statistics

PROVEN_SHARE = 0.9          # G1's target proven share (a target), L4b
S_E_P2 = 1.89               # P2 median, Node only, old non-Postgres repos (harness/p2/C4.md:53-63)
S_E_P2_LABEL = "P2 median, Node only, old non-Postgres repos"
LANES = 4                   # the 4 vCPU container
FAIL_SHARE = 0.10           # more than 10% failing
SLOW_FACTOR = 2.0           # 2x rule


def lab(value, label, why=""):
    return {"value": value, "label": label, "why": why}


def unknown(why):
    return lab(None, "UNKNOWN", why)


def med(xs):
    xs = [x for x in xs if x is not None]
    return statistics.median(xs) if xs else None


# ---------------------------------------------------------------- per-run phase helpers

def vitest_file_p4(f):
    """Phase 4 of one Vitest file (seconds): environmentLoad + setupDuration + prepareDuration + collectDuration (ms in)."""
    return sum(float(f.get(k) or 0) for k in ("environmentLoad", "setupDuration", "prepareDuration", "collectDuration")) / 1000.0


def vitest_file_p5(f):
    return float(f.get("duration") or 0) / 1000.0


def _span(f, a, b):
    if f.get(a) is None or f.get(b) is None:
        return 0.0
    return (float(f[b]) - float(f[a])) / 1000.0


def jest_file_parts(f, runtime_covers=("setupFiles", "setupAfterEnv")):
    """Per Jest file (seconds): env, setupFiles, setupAfterEnv, lower, the part of lower runtime covers,
    runtime, assertions, hooks (None when Jest does not time them), upper_extra = runtime - assertions
    - hooks - covered (never below 0 is NOT enforced: reported as computed)."""
    env = _span(f, "loadTestEnvironmentStart", "loadTestEnvironmentEnd")
    sf = _span(f, "setupFilesStart", "setupFilesEnd")
    sae = _span(f, "setupAfterEnvStart", "setupAfterEnvEnd")
    parts = {"environment": env, "setupFiles": sf, "setupAfterEnv": sae}
    lower = env + sf + sae
    covered = sum(parts[k] for k in runtime_covers)
    runtime = float(f.get("runtime") or 0) / 1000.0
    asserts = float(f.get("assertion_ms") or 0) / 1000.0
    hooks = f.get("hooks_ms")
    hooks_s = float(hooks) / 1000.0 if hooks is not None else 0.0
    extra = runtime - asserts - hooks_s - covered
    return {**parts, "lower": lower, "covered": covered, "runtime": runtime, "assertions": asserts,
            "hooks": None if hooks is None else hooks_s, "upper_extra": extra, "upper": lower + extra}


def jest_first_index(files):
    starts = [(f.get("start") if f.get("start") is not None else float("inf"), i) for i, f in enumerate(files)]
    return min(starts)[1] if starts else None


# ---------------------------------------------------------------- s3

def vitest_s3(iso_walls, noiso_walls, n_files=None, isolate_control=True, fixture_fail=None):
    """Vitest s3 = (median isolated test-command wall - median --no-isolate test-command wall) / median isolated wall.
    Negative removable is reported as measured."""
    if fixture_fail:
        return unknown(f"fixture {fixture_fail} FAIL"), None
    if not isolate_control:
        return unknown("no isolate control in vitest"), None
    mi, mn = med(iso_walls), med(noiso_walls)
    if mi is None or mn is None or mi <= 0:
        return unknown("isolated or no-isolate runs missing"), None
    removable = mi - mn
    return lab(removable / mi, "MEASURED", f"({mi:.3f} - {mn:.3f}) / {mi:.3f}; files={n_files}"), lab(removable, "MEASURED")


def jest_bounds(files):
    """Jest removable bounds from one serial run's files (seconds): (lower, upper).
    lower = sum(env+setupFiles+setupAfterEnv) - first file's; upper = lower + sum over files except the first of
    (runtime - assertions - hooks(where timed) - covered part of lower)."""
    if not files:
        return None, None
    fi = jest_first_index(files)
    parts = [jest_file_parts(f) for f in files]
    lower = sum(p["lower"] for p in parts) - parts[fi]["lower"]
    upper = lower + sum(p["upper_extra"] for i, p in enumerate(parts) if i != fi)
    return lower, upper


def jest_s3(runs_files, serial_walls, fixture_fail=None):
    """runs_files: per serial run, its files list. Bounds are medians over the 3 serial runs; s3 = bound / median wall."""
    if fixture_fail:
        u = unknown(f"fixture {fixture_fail} FAIL")
        return u, u
    b = [jest_bounds(fs) for fs in runs_files]
    lo, up = med([x[0] for x in b]), med([x[1] for x in b])
    w = med(serial_walls)
    if lo is None or up is None or not w:
        u = unknown("serial runs missing")
        return u, u
    return (lab(lo / w, "ESTIMATED", f"lower {lo:.3f} / wall {w:.3f}"),
            lab(up / w, "ESTIMATED", f"upper {up:.3f} / wall {w:.3f}"))


def python_removable(t_last, t_single):
    """removable_wall = T_last - T_single."""
    if t_last is None or t_single is None:
        return unknown("T_last or T_single missing")
    return lab(t_last - t_single, "MEASURED", f"{t_last:.3f} - {t_single:.3f}")


def python_w(par_walls, par_ok, serial_p345):
    """W = median par test-command wall when par passed its rule, else serial(3+4+5)/4 ESTIMATED."""
    if par_ok and med(par_walls) is not None:
        return lab(med(par_walls), "MEASURED", "median par test-command wall")
    s = med(serial_p345)
    if s is None:
        return unknown("serial runs missing")
    return lab(s / LANES, "ESTIMATED", f"serial(3+4+5) {s:.3f} / {LANES}")


def python_s3(removable, w, fixture_fail=None):
    if fixture_fail:
        return unknown(f"fixture {fixture_fail} FAIL")
    if removable["value"] is None:
        return unknown(removable["why"])
    if w["value"] in (None, 0):
        return unknown(w["why"] or "W missing")
    label = "ESTIMATED" if w["label"] == "ESTIMATED" else "MEASURED"
    return lab(removable["value"] / w["value"], label, f"{removable['value']:.3f} / {w['value']:.3f}")


def core_seconds(t_single):
    """(4 - 1) x T_single, ESTIMATED, never in s3."""
    if t_single is None:
        return unknown("T_single missing")
    return lab((LANES - 1) * t_single, "ESTIMATED", f"(4 - 1) x {t_single:.3f}")


# ---------------------------------------------------------------- failure rules

def too_many_failed(failed, total):
    """True when more than 10% of the tests fail."""
    return total > 0 and failed > FAIL_SHARE * total


def reference_set(serial_tests):
    """Tests that pass in all 3 serial runs. serial_tests: list of {id: outcome}."""
    if not serial_tests:
        return set()
    ids = set(serial_tests[0])
    for t in serial_tests[1:]:
        ids &= set(t)
    return {i for i in ids if all(t.get(i) == "passed" for t in serial_tests)}


def fails_reference(ref, run_tests):
    """True when a run fails more than 10% of the reference set (a reference test not 'passed' counts as failed)."""
    if not ref:
        return False
    bad = sum(1 for i in ref if run_tests.get(i) != "passed")
    return bad > FAIL_SHARE * len(ref)


def too_slow(med_run, med_ref):
    return med_run is not None and med_ref is not None and med_run > SLOW_FACTOR * med_ref


def noiso_ok(ref, noiso_tests, noiso_walls, iso_walls, killed=False):
    """Vitest noiso rule: (ok, reason)."""
    if killed:
        return False, "noiso killed at 2x the isolated median"
    mt = med_tests(noiso_tests)
    if mt is not None and fails_reference(ref, mt):
        return False, "noiso fails more than 10% of the reference set"
    if too_slow(med(noiso_walls), med(iso_walls)):
        return False, "noiso median exceeds 2x the isolated median"
    return True, ""


def par_ok(ref, par_tests, par_walls, serial_walls, killed=False):
    if killed:
        return False, "par hung past 2x the serial median (killed)"
    mt = med_tests(par_tests)
    if mt is not None and fails_reference(ref, mt):
        return False, "par fails more than 10% of the reference set"
    if too_slow(med(par_walls), med(serial_walls)):
        return False, "par median exceeds 2x the serial median"
    return True, ""


def med_tests(runs_tests):
    """The tests map of the median run by number of failed tests (the 'median run' of the failure rules)."""
    if not runs_tests:
        return None
    ranked = sorted(runs_tests, key=lambda t: sum(1 for v in t.values() if v in ("failed", "error")))
    return ranked[(len(ranked) - 1) // 2]


# ---------------------------------------------------------------- projections L4b

def _g_side(G, steps, I):
    """Returns (G_used, add_install, note). steps: dict of GitHub per-step seconds or None."""
    if steps:
        sub = sum(v for k, v in steps.items() if k in ("checkout", "toolchain", "cache", "install"))
        return G - sub, False, "GitHub checkout/toolchain/cache/install steps subtracted from G; install not added on our side"
    return G, True, "ratio leans low (pessimistic): our cold install included"


def node_ratio(G, I, P, Rep, s, S_E=None, steps=None):
    """R(s) = G / ([I +] P + Rep x (1 - s x 0.9) / S_E). Returns lab()."""
    if G is None:
        return unknown("G missing")
    if s is None:
        return unknown("s3 UNKNOWN")
    if None in (P, Rep):
        return unknown("phases missing")
    se, se_src = (S_E, "Database D") if S_E else (S_E_P2, S_E_P2_LABEL)
    g, add_i, note = _g_side(G, steps, I)
    if add_i and I is None:
        return unknown("install missing")
    den = (I if add_i else 0.0) + P + Rep * (1 - s * PROVEN_SHARE) / se
    return lab(g / den, "ESTIMATED", f"S_E={se} ({se_src}); {note}")


def python_ratios(G, I, P, W, removable, steps=None):
    """R0 = G / ([I +] P + W); R3 = G / ([I +] P + W - 0.9 x removable_wall); label 'no proof yet'."""
    if G is None:
        u = unknown("G missing")
        return u, u
    g, add_i, note = _g_side(G, steps, I)
    if W["value"] is None or P is None or (add_i and I is None):
        u = unknown(W["why"] if W["value"] is None else "phases missing")
        return u, u
    base = (I if add_i else 0.0) + P + W["value"]
    r0 = lab(g / base, "ESTIMATED", f"no proof yet; {note}")
    if removable["value"] is None:
        return r0, unknown(removable["why"])
    r3 = lab(g / (base - PROVEN_SHARE * removable["value"]), "ESTIMATED", f"no proof yet; {note}")
    return r0, r3


def core_minutes(vcpu, G, I, P, Rep):
    """GitHub = vCPU x G minutes; ours = 4 x (I + P + Rep) minutes."""
    gh = unknown("table has no runner size") if (vcpu is None or G is None) else lab(vcpu * G / 60.0, "ESTIMATED", f"{vcpu} x G")
    ours = unknown("phases missing") if None in (I, P, Rep) else lab(LANES * (I + P + Rep) / 60.0, "ESTIMATED", "4 x (I + P + Rep)")
    return gh, ours
