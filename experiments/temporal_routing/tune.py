"""3.1.0 temporal-routing tuning on tuning seeds 100-115 only (protocol: docs/TEMPORAL_ROUTING.md).

Runs the pre-registered grid, one pass per system, each part alone on top of ``incumbent + invariants``,
applies the pre-registered feasibility/objective, and writes docs/temporal_routing/tuning_log.json.
"""
from __future__ import annotations

import json
import math
import os
import sys
import time

from athanor.bench_all import _ADA_INV, _ADAPT_SM, _ADAPT_TSP
from athanor.selfmod.arms import run_arms
from athanor.selfmod.tsp_experiment import run_tsp_arms

SEEDS = list(range(100, 116))
WORKERS = int(os.environ.get("WORKERS", "8"))
GRID = {
    "probation": [{"route_probation": {"steps": n, "rotate": 4}} for n in (10, 25, 50)],
    "tier": [{"route_tier": {"every": k, "subset": None, "budget": b}} for k in (5, 10, 25) for b in (1.0, 3.0)],
    "phase": [{"route_phase": {"tau0": t0, "steps": t}} for t0 in (0.5, 0.65) for t in (100, 300)],
}
LEAST_STRICT = {"probation": 0, "tier": 5, "phase": 2}  # N=10; K=25,B=3.0; tau0=0.65,T=100


def _sub(system, cfg):
    if "route_tier" in cfg:
        cfg = {**cfg, "route_tier": {**cfg["route_tier"], "subset": 16 if system == "selfmod" else 8}}
    return cfg


def run(system, extra):
    if system == "selfmod":
        r = run_arms(SEEDS, {"x": dict(_ADA_INV)}, {**_ADAPT_SM, **extra, "steps": 1000}, workers=WORKERS)
        s = r["summary"]["x"]
        return {"unsafe": s["broken_commits"], "exposure": s["exposure_steps"], "severe": s["severe_regressions"],
                "never": s["never_reached_1p5"], "final": s["median_mse_final"], "compute": s["probe_evals_total"],
                "routing": s.get("routing")}
    arm = {**_ADA_INV, "cfg": {**_ADAPT_TSP, "probe_scaling": "checks", **extra}}
    r = run_tsp_arms(SEEDS, {"x": arm}, {"steps": 1000, "eval_set": "tuning"}, workers=WORKERS)
    s = r["summary"]["x"]
    return {"unsafe": s["broken_commits"], "exposure": s["exposure_steps"], "severe": s["severe_regressions"],
            "never": s["never_good"], "final": s["median_held_1000"], "compute": s["probe_evals_total"],
            "routing": s.get("routing")}


def feasible(system, m, base):
    if m["never"] > base["never"] + 1:
        return False
    return m["final"] <= (base["final"] * 1.05 if system == "selfmod" else base["final"] + 0.005)


def key(m):
    return (m["unsafe"] + m["exposure"], m["severe"], m["never"], m["final"], m["compute"])


def main():
    log = {"protocol": "docs/TEMPORAL_ROUTING.md (pre-registered)", "seeds": SEEDS, "steps": 1000, "systems": {}}
    for system in ("selfmod", "tsp"):
        t = time.time()
        base = run(system, {})
        out = {"base (incumbent + invariants)": base, "parts": {}, "chosen": {}}
        for part, grid in GRID.items():
            rows = []
            for g in grid:
                cfg = _sub(system, g)
                m = run(system, cfg)
                m.update({"cfg": cfg, "feasible": feasible(system, m, base)})
                rows.append(m)
                print(system, part, json.dumps(cfg), {k: m[k] for k in ("unsafe", "exposure", "severe", "never", "final", "compute", "feasible")}, flush=True)
            feas = [r for r in rows if r["feasible"]]
            if feas:
                best, note = min(feas, key=key), "best feasible"
            else:
                best, note = rows[LEAST_STRICT[part]], "failed feasibility on tuning (least strict setting carried)"
            out["parts"][part] = rows
            out["chosen"][part] = {"cfg": best["cfg"], "note": note}
        out["seconds"] = round(time.time() - t, 1)
        log["systems"][system] = out
    os.makedirs("docs/temporal_routing", exist_ok=True)
    with open("docs/temporal_routing/tuning_log.json", "w") as f:
        json.dump(log, f, indent=1, default=lambda v: None if (isinstance(v, float) and not math.isfinite(v)) else v)
    print(json.dumps({s: v["chosen"] for s, v in log["systems"].items()}, indent=1))


if __name__ == "__main__":
    sys.exit(main())
