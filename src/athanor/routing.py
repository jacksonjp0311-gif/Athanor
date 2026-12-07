"""Temporal routing (3.1.0): spend the gate's strictness over *time*, all opt-in.

The 3.0 gate judges every edit once, at full strictness, on the full probe suite. That is safe
but slow: edits in the REFINE band are never committed, and every step pays for every probe.
Temporal routing adds three independent, opt-in parts. With none enabled, nothing changes
(bit-identical verdicts and ledgers; tested).

(a) **Probation lane** (``route_probation``): an improving, valid, invariant-preserving edit whose
    verdict is REFINE may commit *provisionally*. For the next ``steps`` steps the provisional
    program is re-checked against the pre-probation snapshot on a rotating chunk of ``rotate``
    fresh probes per step (a pool the drift gate never uses). The pooled coherence of everything
    checked so far is the probation signal: a broken probe, or pooled H7 below the refine floor
    (i.e. the change turns out REJECT-grade), rolls the program back to the snapshot, discarding
    any commits made during probation. Surviving ``steps`` steps clears it. One probation at a time.

(b) **Tiered checking** (``route_tier``): every step still runs validity and the invariants
    (cheap, exact). The drift gate runs on a fixed ``subset`` of probes; the full probe suite runs
    only every ``every`` steps, or as soon as the subset drift accumulated since the last full
    check exceeds ``budget``. The full check compares the current program with the last fully
    checked one: a REJECT-grade result rolls back to that checkpoint.

(c) **Phase-aware strictness** (``route_phase``): the H7 threshold follows a FIXED schedule in the
    step count, ``τ(t) = τ0 + (τ − τ0) · min(1, t / steps)``. It never looks at the agent's error,
    so it cannot form the feedback loop documented in TUNING_LOG.md (a tolerance that loosens right
    after a regression).

All three are deterministic functions of the seed and step, so ledgers replay exactly. Ledger rows
gain ``routing`` fields only when a part is enabled.
"""
from __future__ import annotations

import math
from dataclasses import dataclass
from typing import Any, Dict, List, Optional, Sequence

import numpy as np

__all__ = ["RoutingConfig", "rotating_chunk", "subset_indices", "pooled_h7"]

ROUTING_KEYS = ("route_phase", "route_probation", "route_tier")


@dataclass(frozen=True)
class RoutingConfig:
    phase_tau0: Optional[float] = None
    phase_steps: int = 0
    probation_steps: int = 0
    probation_rotate: int = 0
    tier_every: int = 0
    tier_budget: float = math.inf
    tier_subset: int = 0

    @classmethod
    def from_cfg(cls, cfg: Dict[str, Any]) -> "RoutingConfig":
        ph, pr, ti = cfg.get("route_phase"), cfg.get("route_probation"), cfg.get("route_tier")
        kw: Dict[str, Any] = {}
        if ph:
            kw.update(phase_tau0=float(ph["tau0"]), phase_steps=int(ph["steps"]))
            if not (0.0 < kw["phase_tau0"] < 1.0 and kw["phase_steps"] > 0):
                raise ValueError("route_phase needs 0 < tau0 < 1 and steps > 0")
        if pr:
            kw.update(probation_steps=int(pr["steps"]), probation_rotate=int(pr.get("rotate", 4)))
            if kw["probation_steps"] <= 0 or kw["probation_rotate"] <= 0:
                raise ValueError("route_probation needs steps > 0 and rotate > 0")
        if ti:
            b = ti.get("budget")
            kw.update(tier_every=int(ti["every"]), tier_subset=int(ti["subset"]),
                      tier_budget=math.inf if b is None else float(b))
            if kw["tier_every"] <= 0 or kw["tier_subset"] <= 0:
                raise ValueError("route_tier needs every > 0 and subset > 0")
        return cls(**kw)

    @property
    def phase(self) -> bool:
        return self.phase_tau0 is not None

    @property
    def probation(self) -> bool:
        return self.probation_steps > 0

    @property
    def tier(self) -> bool:
        return self.tier_every > 0

    @property
    def enabled(self) -> bool:
        return self.phase or self.probation or self.tier

    def threshold(self, base: float, step: int) -> float:
        """Fixed-schedule H7 threshold (base τ when phase routing is off)."""
        if not self.phase:
            return float(base)
        f = min(1.0, float(step) / float(self.phase_steps))
        return float(self.phase_tau0 + (float(base) - self.phase_tau0) * f)


def subset_indices(n: int, m: int) -> List[int]:
    """``m`` evenly spaced indices out of ``n`` (all of them if m >= n)."""
    if m >= n:
        return list(range(n))
    return sorted({int(round(i * (n - 1) / (m - 1))) for i in range(m)}) if m > 1 else [n // 2]


def rotating_chunk(pool_size: int, m: int, k: int) -> List[int]:
    """The k-th chunk of ``m`` indices, rotating through the pool deterministically."""
    return [(k * m + i) % pool_size for i in range(min(m, pool_size))]


def pooled_h7(dphi: Sequence[float], threshold: float) -> float:
    """Share of checked probes whose coherence C = 1/(1+ΔΦ) is at least τ."""
    d = np.asarray(list(dphi), dtype=float)
    if d.size == 0:
        return 1.0
    return float(np.mean(1.0 / (1.0 + np.abs(d)) >= float(threshold)))
