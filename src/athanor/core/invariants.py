"""Invariant gate (3.1.0): quantities that must stay *exactly* fixed under any accepted change.

ATHANOR's drift channel (ΔΦ → C → H7) is continuous: it bounds *how far* behaviour moves on the
probes. Some failures are small moves that break structure: a tour that silently drops one city,
a function that develops a pole between two probe points. They can cost almost no drift. The
invariant channel is discrete: a system declares invariants ``inv(program) -> value`` (any value
that compares with ``==`` and has a deterministic ``repr``), and an edit is accepted only if every
invariant has the *same* value for the candidate as for the current program. Any change is a hard
REJECT, whatever H7 says. The analogy is a topological charge (e.g. a hopfion's linking number):
an integer that continuous deformation cannot change, so a change in it means the structure broke.

Semantics, chosen so that replay is deterministic:

* an invariant that raises is recorded as the value ``("error", ExceptionType)``; it then matches
  only another error of the same type (a candidate that newly crashes an invariant is rejected);
* each check records ``sha256(repr(value))`` for current and candidate, so ledgers carry the
  evidence without storing large values, and the same program always gives the same digest;
* with no invariants declared, nothing is evaluated or recorded (3.0 behaviour, bit-identical).
"""
from __future__ import annotations

import hashlib
from typing import Any, Callable, Dict, List, Mapping, Optional, Sequence, Tuple, Union

__all__ = ["InvariantSet", "InvariantError", "invariant_digest", "compare_values", "ledger_entry"]

InvariantSpec = Union[None, Callable[[Any], Any], Sequence[Callable[[Any], Any]], Mapping[str, Callable[[Any], Any]]]


class InvariantError(ValueError):
    """A user-side error in how invariants were declared."""


def invariant_digest(value: Any) -> str:
    return hashlib.sha256(repr(value).encode("utf-8")).hexdigest()


def _equal(a: Any, b: Any) -> bool:
    try:
        return bool(a == b)
    except Exception:  # noqa: BLE001 - e.g. numpy arrays: fall back to the canonical repr
        return repr(a) == repr(b)


def compare_values(names: Sequence[str], current: Mapping[str, Any], candidate: Mapping[str, Any]) -> Dict[str, Any]:
    """Gate record for precomputed invariant values: ``passed`` iff every named value is unchanged."""
    per: Dict[str, Dict[str, Any]] = {}
    broken: List[str] = []
    for n in names:
        a, b = current.get(n), candidate.get(n)
        held = _equal(a, b)
        per[n] = {"held": held, "current": invariant_digest(a), "candidate": invariant_digest(b)}
        if not held:
            broken.append(n)
    return {"gate": "INV", "metric": "invariants_held", "value": len(names) - len(broken),
            "limit": len(names), "passed": not broken, "broken": broken, "invariants": per}


def ledger_entry(record: Mapping[str, Any]) -> Dict[str, Any]:
    """Compact ledger form of a gate record: broken names + the candidate's value digests."""
    return {"broken": list(record["broken"]),
            "candidate": {n: v["candidate"] for n, v in record["invariants"].items()}}


def _name(fn: Callable[[Any], Any], i: int) -> str:
    return getattr(fn, "__name__", None) or f"invariant_{i}"


class InvariantSet:
    """A named, ordered set of invariants. ``InvariantSet(None)`` is empty and inert."""

    def __init__(self, invariants: InvariantSpec = None):
        items: List[Tuple[str, Callable[[Any], Any]]] = []
        if invariants is None:
            pass
        elif callable(invariants):
            items = [(_name(invariants, 0), invariants)]
        elif isinstance(invariants, Mapping):
            items = [(str(k), v) for k, v in invariants.items()]
        else:
            try:
                seq = list(invariants)
            except TypeError as exc:
                raise InvariantError("invariants must be a callable, a list of callables or a {name: callable} "
                                     f"mapping, got {type(invariants).__name__}") from exc
            items = [(_name(fn, i), fn) for i, fn in enumerate(seq)]
        names = [n for n, _ in items]
        for n, fn in items:
            if not callable(fn):
                raise InvariantError(f"invariant {n!r} must be a callable: invariant(program) -> value")
        if len(set(names)) != len(names):
            raise InvariantError(f"invariant names must be unique, got {names}; pass a {{name: callable}} mapping")
        self.items = items

    def __len__(self) -> int:
        return len(self.items)

    def __bool__(self) -> bool:
        return bool(self.items)

    @property
    def names(self) -> List[str]:
        return [n for n, _ in self.items]

    def values(self, program: Any) -> Dict[str, Any]:
        out: Dict[str, Any] = {}
        for n, fn in self.items:
            try:
                out[n] = fn(program)
            except Exception as exc:  # noqa: BLE001 - a failing invariant is a measured value
                out[n] = ("error", type(exc).__name__)
        return out

    def compare(self, current: Mapping[str, Any], candidate: Mapping[str, Any]) -> Dict[str, Any]:
        """The gate record: which invariants held, with value digests for the ledger."""
        return compare_values(self.names, current, candidate)

    def check(self, current_program: Any, candidate_program: Any,
              current_values: Optional[Mapping[str, Any]] = None) -> Dict[str, Any]:
        cur = current_values if current_values is not None else self.values(current_program)
        return self.compare(cur, self.values(candidate_program))
