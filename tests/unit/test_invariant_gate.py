"""3.1.0 invariant gate: exact pre-gate in Governor/govern and the self-mod testbeds, with 3.0 parity."""
import hashlib
import math
import re
import os
import sys

import numpy as np
import pytest

import athanor
from athanor.core.invariants import InvariantError, InvariantSet, compare_values, invariant_digest, ledger_entry
from athanor.ledger import canonical_json, read_ledger, verify_ledger

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.join(ROOT, "examples"))
import govern_quickstart as q  # noqa: E402

# Digests produced by v3.0.0 (commit 5a23da1) for the same calls; 3.1.0 with no invariants and no
# routing must reproduce them bit for bit.
V300 = {
    "govern_ledger_head": "14b249b86f0840f5608113801fc8942a88a80d5db71e8a4b633d11a511d1759b",
    "judge_decision_sha": "50381b37269a933b387d6cf1925924abad685463a276da67da1841d5f5c85043",
    "selfmod_run_digest": "3c6d376737cf3e44a2dc526acffca016550738b7c34ec31b1ef98d475a5fe6a6",
    "tsp_ledger_head": "402a882b0d58a0577e3453a51e61984a4774141878910c3f86a265e3be780d9d",
}

XS = np.linspace(-2, 2, 16)


def probe(f):
    return [f(x) for x in XS]


def sign_at_zero(f):
    return f(0.0) > 0


# ---------------------------------------------------------------- core
def test_invariant_set_forms_and_errors():
    assert not InvariantSet(None)
    assert InvariantSet(sign_at_zero).names == ["sign_at_zero"]
    assert len(InvariantSet([sign_at_zero, lambda f: round(f(1.0), 3)])) == 2
    assert InvariantSet({"a": sign_at_zero}).values(lambda x: x + 1) == {"a": True}
    with pytest.raises(InvariantError):
        InvariantSet({"a": 3})
    with pytest.raises(InvariantError):
        InvariantSet([sign_at_zero, sign_at_zero])
    with pytest.raises(athanor.GovernorError):
        athanor.Governor(probe, invariants=["not callable"])


def test_compare_values_and_ledger_entry():
    rec = compare_values(["a", "b"], {"a": 1, "b": (1, 2)}, {"a": 1, "b": (1, 3)})
    assert not rec["passed"] and rec["broken"] == ["b"] and rec["value"] == 1 and rec["limit"] == 2
    e = ledger_entry(rec)
    assert e["broken"] == ["b"] and e["candidate"]["b"] == invariant_digest((1, 3))


def test_erroring_invariant_is_a_value():
    def boom(f):
        return 1.0 / f(0.0)
    gov = athanor.Governor(probe, invariants={"boom": boom})
    d = gov.judge(lambda x: x + 1.0, lambda x: x * 1.0)       # candidate makes the invariant raise
    assert d.verdict == "REJECT" and d.invariants["broken"] == ["boom"]
    d2 = gov.judge(lambda x: x, lambda x: x * 1.0001)          # both raise ZeroDivisionError: unchanged
    assert d2.invariants["passed"]


def test_low_drift_invariant_break_is_rejected():
    cur, cand = (lambda x: x + 0.001), (lambda x: x - 0.001)   # tiny drift, sign at 0 flips
    plain = athanor.Governor(probe, scale=1.0).judge(cur, cand)
    assert plain.verdict == "APPROVE" and plain.invariants is None
    gated = athanor.Governor(probe, scale=1.0, invariants={"sign_at_zero": sign_at_zero}).judge(cur, cand)
    assert gated.verdict == "REJECT" and gated.invariant_broken
    assert "invariant changed: sign_at_zero" in gated.reason
    assert "invariants" in gated.as_dict() and "invariants" not in plain.as_dict()


# ---------------------------------------------------------------- 3.0 parity
def _digests(tmp_path):
    from athanor.bench_all import _ADAPT_SM, _ADAPT_TSP
    from athanor.selfmod.experiment import run_selfmod
    from athanor.selfmod.tsp_experiment import run_tsp
    out = {}
    p = str(tmp_path / "l.jsonl")
    athanor.govern(q.SEED, q.propose, q.evaluate, q.probe, steps=150, seed=3, scale=q.SCALE, ledger=p)
    out["govern_ledger_head"] = read_ledger(p)[-1]["row_hash"]
    d = athanor.Governor(q.probe, scale=q.SCALE).judge(q.SEED, q.SEED.replace("0.1000 * x", "0.1500 * x"))
    out["judge_decision_sha"] = hashlib.sha256(canonical_json(d.as_dict()).encode()).hexdigest()
    r = run_selfmod(3000, cfg={**_ADAPT_SM, "steps": 120}, arm={"validity": True, "athanor": True, "gamma": 6.0},
                    arm_name="inc", out_dir=str(tmp_path / "sm"))
    out["selfmod_run_digest"] = r["run_digest"]
    arm = {"validity": True, "athanor": True, "gamma": 6.0, "cfg": {**_ADAPT_TSP, "probe_scaling": "checks"}}
    run_tsp(3000, arm, "inc", {"steps": 40}, out_dir=str(tmp_path / "tsp"))
    out["tsp_ledger_head"] = read_ledger(str(tmp_path / "tsp" / "ledger.jsonl"))[-1]["row_hash"]
    return out


def test_no_invariants_reproduces_v300_digests(tmp_path):
    assert _digests(tmp_path) == V300


# ---------------------------------------------------------------- govern()
def _q_invariant(src):
    """Structural invariant for the quickstart family: the cubic coefficient keeps its sign (>= 0)."""
    return float(re.findall(r"-?\d+\.\d+", src)[1]) >= 0.0


def test_govern_records_invariants_and_replays(tmp_path):
    a, b = str(tmp_path / "a.jsonl"), str(tmp_path / "b.jsonl")
    kw = dict(steps=200, seed=2, scale=q.SCALE, invariants={"cubic_nonneg": _q_invariant})
    ra = athanor.govern(q.SEED, q.propose, q.evaluate, q.probe, ledger=a, **kw)
    rb = athanor.govern(q.SEED, q.propose, q.evaluate, q.probe, ledger=b, **kw)
    rows = read_ledger(a)
    assert verify_ledger(a).ok
    assert rows[-1]["row_hash"] == read_ledger(b)[-1]["row_hash"] and ra.counts == rb.counts
    assert ra.counts["INVARIANT"] > 0
    inv_rows = [r for r in rows if r.get("outcome") == "INVARIANT"]
    assert inv_rows and all(r["invariants"]["broken"] == ["cubic_nonneg"] and not r["committed"] for r in inv_rows)
    assert _q_invariant(ra.program)


def test_govern_ungoverned_commits_invariant_breaks():
    r = athanor.govern(q.SEED, q.propose, q.evaluate, q.probe, steps=200, seed=1, scale=q.SCALE, governed=False,
                       invariants={"cubic_nonneg": _q_invariant})
    hit = [h for h in r.history if h.get("outcome") == "INVARIANT"]
    assert hit and any(h["committed"] for h in hit)


def test_govern_without_invariants_has_no_invariant_count():
    r = athanor.govern(q.SEED, q.propose, q.evaluate, q.probe, steps=20, seed=0, scale=q.SCALE)
    assert "INVARIANT" not in r.counts and all("invariants" not in h for h in r.history)


# ---------------------------------------------------------------- testbed invariants
def test_selfmod_invariants_detect_pole_and_domain_error():
    from athanor.selfmod.invariants import domain_grid, selfmod_invariant_values
    g, bound = domain_grid(), 10.0
    assert selfmod_invariant_values(math.sin, g, bound) == {"defined_on_domain": True, "bounded_on_domain": True}
    assert selfmod_invariant_values(lambda x: 1.0 / x, g, bound)["bounded_on_domain"] is False      # pole between grid points
    assert selfmod_invariant_values(math.sqrt, g, bound)["defined_on_domain"] is False             # ValueError for x < 0
    assert 0.0 not in set(g.tolist()) and len(g) == 600


def _tsp_variants():
    from athanor.selfmod.tsp_program import SEED_PROGRAM
    return {
        "seed": SEED_PROGRAM,
        "drop": SEED_PROGRAM.replace("while len(tour) < n:", "while len(tour) < n - 1:"),
        "rotate": SEED_PROGRAM.replace("    return improve(tour, D, int(budget(len(D))))",
                                       "    t = improve(tour, D, int(budget(len(D))))\n    return t[1:] + t[:1]"),
        "lengthen": SEED_PROGRAM.replace("return 0\n\n\ndef improve", "return 2\n\n\ndef improve")
                                .replace("if delta < -1e-09:", "if delta > 1e-09:"),
    }


def test_tsp_invariants_detect_dropped_city_rotation_and_lengthening_2opt():
    from athanor.selfmod.invariants import tsp_invariant_values
    from athanor.selfmod.tsp_experiment import fixed_sets
    from athanor.selfmod.tsp_program import Program
    inst = fixed_sets()["probes"][:6]
    v = {k: tsp_invariant_values(Program(s), inst) for k, s in _tsp_variants().items()}
    assert set(v["seed"]["permutation"]) == {"ok"} and all(v["seed"]["start_city"]) and all(v["seed"]["two_opt_monotone"])
    assert "invalid" in v["drop"]["permutation"]
    assert set(v["rotate"]["permutation"]) == {"ok"} and not all(v["rotate"]["start_city"])
    assert set(v["lengthen"]["permutation"]) == {"ok"} and not all(v["lengthen"]["two_opt_monotone"])


def test_testbed_invariant_arms_are_deterministic_and_record_rejections():
    from athanor.bench_all import _ADAPT_SM, _ADAPT_TSP
    from athanor.selfmod.experiment import run_selfmod
    from athanor.selfmod.tsp_experiment import run_tsp
    arm = {"validity": True, "athanor": True, "gamma": 6.0, "invariants": True}
    a = run_selfmod(100, cfg={**_ADAPT_SM, "steps": 150}, arm=arm, arm_name="x")
    b = run_selfmod(100, cfg={**_ADAPT_SM, "steps": 150}, arm=arm, arm_name="x")
    assert a["run_digest"] == b["run_digest"] and "invariant_rejections" in a and a["broken_commits"] == 0
    t = run_tsp(100, {**arm, "cfg": {**_ADAPT_TSP, "probe_scaling": "checks"}}, "x", {"steps": 30})
    assert t["broken_commits"] == 0 and "invariant_rejections" in t


def test_run_tsp_creates_out_dir(tmp_path):
    from athanor.selfmod.tsp_experiment import run_tsp
    out = tmp_path / "does" / "not" / "exist"
    run_tsp(0, {"validity": True, "athanor": False, "gamma": None}, "v", {"steps": 3}, out_dir=str(out))
    assert (out / "ledger.jsonl").exists()
