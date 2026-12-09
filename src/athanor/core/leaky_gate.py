"""Leaky drift accumulator: RCTT-derived bound that pins total drift independent of chain length.

ρ < 1 gives an m-free error budget: accumulated residue stays ≤ d_max / (1-ρ) no matter how long the chain.
The hard worst-probe cap closes the 1e22-σ hole regardless of ρ.
"""
from __future__ import annotations

import math
from dataclasses import dataclass
from typing import Optional


@dataclass
class LeakyState:
    acc: float = 0.0
    steps: int = 0
    blocked: int = 0

    def as_dict(self):
        return {"acc": self.acc, "steps": self.steps, "blocked": self.blocked}


class LeakyDriftGate:
    """ρ-bounded leaky accumulator + hard worst-probe barrier.

    On each step:
        acc = ρ * acc + |d|
        if acc > h or |d| > barrier: block (REJECT)
        else: allow and keep the updated acc
    Bound: steady-state acc ≤ d_max / (1-ρ) when ρ < 1.
    """

    def __init__(self, rho: float = 0.9, h: float = 1.0, barrier: float = 10.0):
        if not (0.0 < rho < 1.0):
            raise ValueError(f"rho must be in (0, 1), got {rho}")
        if h <= 0 or barrier <= 0:
            raise ValueError("h and barrier must be positive")
        self.rho = float(rho)
        self.h = float(h)
        self.barrier = float(barrier)
        self.state = LeakyState()

    def step(self, d: float) -> tuple[bool, str]:
        """Return (allowed, reason). Updates internal state."""
        if not math.isfinite(d):
            d = self.barrier * 2
        self.state.steps += 1
        if abs(d) > self.barrier:
            self.state.blocked += 1
            return False, "worst-probe barrier"
        new_acc = self.rho * self.state.acc + abs(d)
        if new_acc > self.h:
            self.state.blocked += 1
            return False, "leaky accumulator exceeded h"
        self.state.acc = new_acc
        return True, "ok"

    def reset(self):
        self.state = LeakyState()

    def bound(self, d_max: Optional[float] = None) -> float:
        """Theoretical steady-state ceiling."""
        dm = d_max if d_max is not None else self.barrier
        return dm / (1.0 - self.rho)
