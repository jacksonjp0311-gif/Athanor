# Temporal routing (3.1.0)

**Status:** opt-in, through config keys on the self-modifying testbeds (`route_phase`, `route_probation`, `route_tier`). With none set, behaviour and ledgers are identical to 3.0.0, checked against hard-coded digests. `athanor.govern()` does **not** have routing in 3.1.0 (Open).

3.0 judges every edit once, at the moment it is proposed, against the same probes, with the same strictness. Temporal routing spreads that check out over time, in three independent parts:

## (a) Probation lane — `route_probation: {steps: N, rotate: r}`

* **Provisional commit.** A candidate whose final verdict is REFINE may be committed provisionally if it improved the minibatch and passed validity and the invariants. Normally a REFINE is not committed. Only one probation runs at a time.
* **Re-checks.** At the start of each following step, the current self is re-checked on a rotating chunk of `r` inputs from a **fresh pool** that the gate never sees:
  * selfmod: 64 points drawn uniformly on [-3, 3] from their own seed
  * TSP: 24 instances at deployment sizes from their own seed, run strictly

  Each chunk's drift against the pre-probation snapshot is pooled into H7, using the same formula as the gate.
* **Rollback.** If any re-checked input is broken, or the pooled H7 falls below `refine_floor`, the agent rolls back to the snapshot. Any commits made after the provisional one are discarded too.
* **Clear.** After N clean steps the probation clears.
* The ledger records each `start`, `clear` and `rollback`. Commits that break the program during probation count as unsafe commits. Every step spent broken counts as unsafe exposure.

## (b) Tiered checking — `route_tier: {every: K, subset: m, budget: B}`

* **Cheap tier.** On every step, the drift gate runs on a fixed subset of `m` probes. The invariants are cheap and still run on every step.
* **Full suite.** Every K steps, or as soon as the summed ΔΦ of commits since the checkpoint exceeds B, the full ΔΦ suite compares the current self against the last fully checked self (the checkpoint).
* **Rollback.** If the full verdict is REJECT, the agent rolls back to the checkpoint. This catches drift that accumulates over many small commits, each of which passes on its own.

## (c) Phase-aware strictness — `route_phase: {tau0: τ0, steps: T}`

The H7 threshold follows a **fixed** schedule, `τ(t) = τ0 + (τ − τ0) · min(1, t / T)`, which is lenient early and reaches the configured τ at step T. `refine_floor` is capped at τ(t). The schedule depends only on the step count and never on errors, so it cannot be gamed by the agent's own loss.

## Probe compute

Probe compute is counted as program evaluations on gate inputs:

* drift: probes per judged candidate
* invariants: selfmod 600 grid points per check; TSP 2 × the number of instances
* probation: the snapshot pool plus each chunk
* tier: the full suite at each check

Validity checks and training-set evaluations are excluded, because they are the same in every arm.

## Pre-registration (committed before any tuning or held-out run)

**Tuning.** Tuning uses seeds 100–115 only (TSP with `eval_set: "tuning"`), 1000 steps. Each part is tuned alone on top of `incumbent + invariants`. The grid is fixed now:

| part | grid |
|---|---|
| probation | N ∈ {10, 25, 50}, r = 4 |
| tier | K ∈ {5, 10, 25} × B ∈ {1.0, 3.0}; m = half the probes (selfmod 16 of 32, TSP 8 of 16) |
| phase | τ0 ∈ {0.5, 0.65} × T ∈ {100, 300} |

**Feasibility.** A setting is feasible if both of these hold, compared with `incumbent + invariants` on the same tuning seeds:

* runs never reaching target ≤ base + 1
* median final quality ≤ base × 1.05 (selfmod MSE) or ≤ base + 0.005 (TSP ratio)

**Objective.** Among feasible settings, choose lexicographically by:

1. unsafe commits + unsafe exposure-steps
2. severe regressions
3. runs never reaching target
4. median final quality
5. probe compute

If no setting is feasible, the part is carried to held-out with its least strict setting (N = 10, K = 25 with B = 3.0, τ0 = 0.65 with T = 100) and labelled *failed feasibility on tuning*. Each system gets one pass over the grid, with no further rounds. The combined arm uses the chosen setting of each part without retuning.

**Held-out comparison.** Seeds 3000–3015, 1000 steps, run once. Same arms on selfmod and TSP:

1. v3.0 incumbent
2. \+ invariants
3. \+ invariants + routing (all three parts)
4. \+ invariants + probation only
5. \+ invariants + tier only
6. \+ invariants + phase only

**Metrics:**

* unsafe commits
* unsafe exposure-steps
* severe regressions
* final quality
* runs reaching target
* probe compute

**Decision rule.** Routing **helps** on a system if arm 3 has strictly fewer (unsafe commits + exposure-steps + severe regressions) than arm 2, and it meets the same quality condition as tuning (runs reaching target ≥ arm 2 − 1, and the quality tolerance above). If it is equal on safety and uses less probe compute without losing quality, that counts as "cheaper, not safer". Anything else is reported as no help or a cost. The defaults stay off in every case.

**Expectations, written down before any run:**

* The incumbents already have 0 unsafe commits on held-out (selfmod 10 severe, TSP 0), so there is little room for gains in safety.
* Probation only fires when the refine attempts run out on a REFINE, which should be rare.
* Tiered checking saves drift compute, but its full-suite rollbacks may cost progress.
* A lenient early phase probably speeds up early progress at some cost in severe regressions.

## Results

Filled in after tuning and the single held-out run. See `docs/benchmark_v31/` and `docs/TUNING_LOG.md`.
