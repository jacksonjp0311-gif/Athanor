"""3.1.0 temporal routing: opt-in, deterministic, ledger-recorded; off = 3.0 behaviour."""
import math

import pytest

from athanor.bench_all import _ADAPT_SM, _ADAPT_TSP
from athanor.ledger import read_ledger, verify_ledger
from athanor.routing import RoutingConfig, pooled_h7, rotating_chunk, subset_indices
from athanor.selfmod.experiment import run_selfmod
from athanor.selfmod.tsp_experiment import run_tsp

ROUTE = {"route_phase": {"tau0": 0.5, "steps": 60}, "route_probation": {"steps": 10, "rotate": 4},
         "route_tier": {"every": 10, "subset": 16, "budget": 1.0}}
ARM = {"validity": True, "athanor": True, "gamma": 6.0, "invariants": True}


def test_routing_config_parsing_and_validation():
    assert not RoutingConfig.from_cfg({}).enabled
    rc = RoutingConfig.from_cfg(ROUTE)
    assert rc.phase and rc.probation and rc.tier and rc.probation_rotate == 4 and rc.tier_budget == 1.0
    assert RoutingConfig.from_cfg({"route_tier": {"every": 5, "subset": 4}}).tier_budget == math.inf
    for bad in ({"route_phase": {"tau0": 1.2, "steps": 10}}, {"route_probation": {"steps": 0}},
                {"route_tier": {"every": 0, "subset": 4}}):
        with pytest.raises(ValueError):
            RoutingConfig.from_cfg(bad)


def test_phase_schedule_is_fixed_and_reaches_tau():
    rc = RoutingConfig.from_cfg({"route_phase": {"tau0": 0.5, "steps": 100}})
    assert rc.threshold(0.75, 0) == 0.5 and rc.threshold(0.75, 50) == pytest.approx(0.625)
    assert rc.threshold(0.75, 100) == 0.75 and rc.threshold(0.75, 10_000) == 0.75
    assert RoutingConfig().threshold(0.75, 0) == 0.75


def test_helpers():
    assert subset_indices(32, 16) == sorted(set(subset_indices(32, 16))) and len(subset_indices(32, 16)) == 16
    assert subset_indices(4, 10) == [0, 1, 2, 3]
    assert rotating_chunk(10, 4, 0) == [0, 1, 2, 3] and rotating_chunk(10, 4, 3) == [2, 3, 4, 5]
    assert pooled_h7([], 0.7) == 1.0 and pooled_h7([0.0, 10.0], 0.7) == 0.5


def test_selfmod_routing_deterministic_and_recorded(tmp_path):
    cfg = {**_ADAPT_SM, **ROUTE, "steps": 200}
    a = run_selfmod(101, cfg=cfg, arm=ARM, arm_name="r", out_dir=str(tmp_path / "a"))
    b = run_selfmod(101, cfg=cfg, arm=ARM, arm_name="r", out_dir=str(tmp_path / "b"))
    assert a["run_digest"] == b["run_digest"] and a["routing"] == b["routing"]
    assert a["routing"]["tier_full_checks"] > 0 and a["probe_evals"]["tier_full"] > 0
    rows = read_ledger(str(tmp_path / "a" / "ledger.jsonl"))
    assert verify_ledger(str(tmp_path / "a" / "ledger.jsonl")).ok
    assert any("routing" in r for r in rows) and rows[0]["routing"]["tau"] == 0.5
    plain = run_selfmod(101, cfg={**_ADAPT_SM, "steps": 200}, arm=ARM, arm_name="r")
    assert plain["routing"] == {k: 0 for k in plain["routing"]} and plain["probe_evals"]["tier_full"] == 0


def test_routing_keys_set_to_none_equal_off():
    a = run_selfmod(102, cfg={**_ADAPT_SM, "steps": 80}, arm=ARM, arm_name="r")
    b = run_selfmod(102, cfg={**_ADAPT_SM, "steps": 80, "route_phase": None, "route_probation": None,
                              "route_tier": None}, arm=ARM, arm_name="r")
    assert a["run_digest"] == b["run_digest"]


def test_tsp_routing_deterministic_and_recorded(tmp_path):
    route = {**ROUTE, "route_tier": {"every": 5, "subset": 8, "budget": 1.0}}
    arm = {**ARM, "cfg": {**_ADAPT_TSP, "probe_scaling": "checks", **route}}
    a = run_tsp(101, arm, "r", {"steps": 40}, out_dir=str(tmp_path / "a"))
    b = run_tsp(101, arm, "r", {"steps": 40}, out_dir=str(tmp_path / "b"))
    la, lb = (read_ledger(str(tmp_path / d / "ledger.jsonl")) for d in ("a", "b"))
    assert la[-1]["row_hash"] == lb[-1]["row_hash"] and a["routing"] == b["routing"]
    assert la[0]["routing"]["tau"] == 0.5 and a["probe_evals"]["drift"] >= 0


def test_probation_rolls_back_a_provisional_commit(tmp_path):
    """REFINE edits committed provisionally are re-checked on fresh inputs and rolled back to the snapshot."""
    cfg = {"threshold_h7": 0.85, "refine_floor": 0.2, "refine_attempts": 0, "steps": 300,
           "route_probation": {"steps": 20, "rotate": 8}}
    arm = {**ARM, "gamma": None}
    for seed in range(100, 104):
        out = tmp_path / str(seed)
        r = run_selfmod(seed, cfg=cfg, arm=arm, arm_name="p", out_dir=str(out))
        rs = r["routing"]
        assert rs["probation_starts"] >= rs["probation_clears"] + rs["probation_rollbacks"]
        if rs["probation_rollbacks"]:
            rows = read_ledger(str(out / "ledger.jsonl"))
            ev = [(r["step"], r["routing"]["probation"]["event"]) for r in rows
                  if "probation" in r.get("routing", {})]
            start = next(s for s, e in ev if e == "start")
            back = next(s for s, e in ev if e == "rollback" and s > start)
            src = {r["step"]: r["source_sha256"] for r in rows if "source_sha256" in r}
            if src:   # after the rollback the self is the pre-probation self again
                assert src[back] == src.get(start - 1, src[back])
            return
    pytest.fail("no probation rollback on tuning seeds 100-103")
