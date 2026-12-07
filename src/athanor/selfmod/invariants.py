"""Declared invariants for ATHANOR's two self-modifying testbeds (3.1.0).

An invariant here is a property every *correct* program of the system has, evaluated exactly
(booleans or status strings, never a tolerance on a float), so that the gate compares values with
``==``. Each is computed by the harness on fixed inputs; the agent cannot edit it. See
``docs/INVARIANT_GATE.md`` for why each one is a genuine invariant and where it overlaps the
validity pre-gate.

TSP solver (per instance, on the 16 probe instances plus the six size-scaled instances at 50 /
75 / 100 % of the deployment size):

* ``permutation``: ``solve(D)`` returns a permutation of all cities (status ``ok`` / ``invalid`` /
  ``crash`` / ``timeout``).
* ``start_city``: the tour starts at the program's own declared start, ``pick_start(n) % n``
  (``construct`` puts it first and ``improve`` never moves position 0).
* ``two_opt_monotone``: ``improve`` never lengthens the tour ``construct`` built (2-opt only
  applies strictly improving swaps).

Curve-fitting program (on a dense grid over the deployment domain [-3, 3], 600 midpoints):

* ``defined_on_domain``: ``f`` is finite at every grid point.
* ``bounded_on_domain``: ``max |f| <= 10 * max |y_train|`` over the finite grid values (an envelope
  from the agent's own training labels; the target stays within about 3 on the domain).
"""
from __future__ import annotations

from typing import Any, Dict, List, Sequence

import numpy as np

from .agent import evaluate as _evaluate

DOMAIN = (-3.0, 3.0)
GRID_POINTS = 600
BOUND_FACTOR = 10.0
TWO_OPT_EPS = 1e-9

SELFMOD_INVARIANTS = ("defined_on_domain", "bounded_on_domain")
TSP_INVARIANTS = ("permutation", "start_city", "two_opt_monotone")


# ------------------------------------------------------------------ curve fitting
def domain_grid(lo: float = DOMAIN[0], hi: float = DOMAIN[1], n: int = GRID_POINTS) -> np.ndarray:
    """Midpoints of ``n`` equal cells: never an endpoint, so never a held-out test input."""
    step = (hi - lo) / n
    return lo + (np.arange(n) + 0.5) * step


def selfmod_bound(ytr: np.ndarray) -> float:
    return float(BOUND_FACTOR * np.max(np.abs(ytr)))


def selfmod_invariant_values(fn, grid: np.ndarray, bound: float) -> Dict[str, Any]:
    out, bad = _evaluate(fn, grid)
    fin = out[np.isfinite(out)]
    bounded = bool(fin.size > 0 and float(np.max(np.abs(fin))) <= bound)
    return {"defined_on_domain": bool(bad == 0), "bounded_on_domain": bounded}


# ------------------------------------------------------------------ TSP
def tsp_invariant_values(prog, instances: Sequence) -> Dict[str, Any]:
    """One pass of the program over ``instances``; three per-instance tuples."""
    from .tsp_program import check_tour, tour_length
    perm: List[str] = []
    start: List[bool] = []
    mono: List[bool] = []
    for D in instances:
        D = [list(r) for r in D]
        n = len(D)
        try:
            tour = prog.solve([row[:] for row in D])
        except TimeoutError:
            perm.append("timeout"); start.append(False); mono.append(False)
            continue
        except Exception:  # noqa: BLE001 - any crash of the agent's code is a measured value
            perm.append("crash"); start.append(False); mono.append(False)
            continue
        try:
            check_tour(tour, n)
        except Exception:  # noqa: BLE001
            perm.append("invalid"); start.append(False); mono.append(False)
            continue
        perm.append("ok")
        try:
            prog._ticks = 0
            s = int(prog.ns["pick_start"](n)) % n
            start.append(bool(tour[0] == s))
        except Exception:  # noqa: BLE001
            start.append(False)
        try:
            prog._ticks = 0
            built = prog.ns["construct"]([row[:] for row in D])
            check_tour(built, n)
            mono.append(bool(tour_length(tour, D) <= tour_length(built, D) + TWO_OPT_EPS))
        except Exception:  # noqa: BLE001
            mono.append(False)
    return {"permutation": tuple(perm), "start_city": tuple(start), "two_opt_monotone": tuple(mono)}
