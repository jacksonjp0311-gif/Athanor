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

## Tuning (seeds 100–115 only)

The full log is in [`temporal_routing/tuning_log.json`](temporal_routing/tuning_log.json), produced by `experiments/temporal_routing/tune.py`. The base is `incumbent + invariants` on the tuning seeds:

* selfmod: 0 unsafe, 1 severe, 2 never, final MSE 0.802
* TSP: 0 unsafe, 2 severe, 3 never, final ratio 1.031

| system | part | grid result | chosen |
|---|---|---|---|
| selfmod | probation | N = 10 / 25 / 50 identical (1 severe, 2 never, MSE 0.801) — 4 starts, 3 clears, 1 rollback | N = 10 (fewest compute) |
| selfmod | tier | K = 5: 0 severe, 1 never, MSE 0.774; K = 10: 0 severe, 1 never, MSE 0.662 (B = 1) / 0.638 (B = 3); K = 25: 3 never, MSE 1.70–1.79 (infeasible) | K = 10, B = 3.0 |
| selfmod | phase | τ0 0.5: severe 8 (T 100) / 17 (T 300); τ0 0.65: severe 3 (T 100) / 7 (T 300); all 0 never | τ0 = 0.65, T = 100 |
| TSP | probation | N = 10 / 25 / 50 identical (2 severe, 3 never, ratio 1.032) — 4 starts, 1 clear, 3 rollbacks | N = 10 |
| TSP | tier | **no feasible setting**: K = 5 / 10 gave 1 unsafe commit, 32 exposure-steps, 6 never, ratio 1.138; K = 25 gave 0 unsafe, 6 never, ratio 1.181 | least strict, K = 25, B = 3.0 (*failed feasibility on tuning*) |
| TSP | phase | τ0 0.5 / T 100: 2 severe, 2 never, ratio 1.033 (feasible); τ0 0.5 / T 300 and τ0 0.65 / T 300 infeasible on ratio | τ0 = 0.5, T = 100 |

Two findings already show on the tuning seeds:

* **N had no effect.** Every rollback happened within the first 10 steps of a probation, so N = 10, 25 and 50 gave identical runs apart from probe compute.
* **Tiered checking let a breaking edit through on TSP.** The cheap tier saw 8 of the 16 probes, and one edit that broke on held-out passed it. That is the price of checking fewer probes.

The selfmod tuning comparison on seeds 100–103 also had an earlier smoke run (`τ0 0.6 / T 200`, `N 25`, `K 10 / m 8 / B 2`). It was plumbing only and was run before the grid was written. None of its settings is in the grid or was selected.

## Results (held-out seeds 3000–3015, 1000 steps, run once)

Full tables: [`benchmark_v31/results.md`](benchmark_v31/results.md).

| system | arm | unsafe commits | unsafe exposure-steps | severe | final quality | runs reaching target | probe compute | probation start/clear/rollback | tier checks/rollbacks |
|---|---|---:|---:|---:|---:|---:|---:|---|---|
| curve fit | 3.0 incumbent | 0 | 0 | 10 | MSE 0.930 | 13/16 | 873,456 | – | – |
| curve fit | + invariants | 0 | 0 | **1** | MSE 0.897 | 13/16 | 2,430,366 | – | – |
| curve fit | **+ invariants + routing** | 0 | 0 | 5 | MSE **0.661** | **16/16** | 1,988,450 | 3/0/2 | 931/23 |
| curve fit | + invariants + probation only | 0 | 0 | 1 | MSE 0.897 | 13/16 | 2,434,930 | 3/2/1 | – |
| curve fit | + invariants + tier only | 0 | 0 | **0** | MSE 0.959 | 14/16 | 2,203,020 | – | 854/36 |
| curve fit | + invariants + phase only | 0 | 0 | 5 | MSE 0.833 | 16/16 | 2,316,198 | – | – |
| TSP | 3.0 incumbent | 0 | 0 | 0 | ratio 1.049 | 9/16 | 10,272 | – | – |
| TSP | + invariants | 0 | 0 | 0 | ratio 1.069 | 8/16 | 38,072 | – | – |
| TSP | **+ invariants + routing** | 0 | 0 | 1 | ratio 1.177 | 8/16 | 33,868 | 5/0/5 | 42/14 |
| TSP | + invariants + probation only | 0 | 0 | 0 | ratio 1.069 | 10/16 | 38,624 | 8/4/4 | – |
| TSP | + invariants + tier only | 0 | 0 | 1 | ratio 1.177 | 5/16 | 39,960 | – | 72/13 |
| TSP | + invariants + phase only | 0 | 0 | 0 | ratio **1.047** | 10/16 | 35,660 | – | – |

**The pre-registered decision (routing arm vs + invariants): routing does not help on either system.**

* **Curve fit: a safety cost.** Unsafe commits + exposure-steps + severe regressions went from 1 to 5, and the rule needs a strict decrease. Quality and compute both improved: final MSE 0.661 against 0.897, 16/16 runs reached target against 13/16, and probe compute was 18 % lower. In practice routing traded 4 severe regressions for speed, and the phase part is where that came from (phase alone: 5 severe, 16/16).
* **TSP: a cost.** Severe regressions went from 0 to 1, and the median final ratio stayed at the starting program's 1.177. The tier part did that. Its full-suite check compares the current self against the last checkpoint, and large *accumulated* improvements show up as large drift, so 14 rollbacks undid real progress. Commits fell from 186 to 71. Tier had already failed feasibility on tuning and was carried as the least strict setting, as pre-registered.

**The parts on their own (descriptive; no decision rule was registered for them):**

* **Tier on the curve fit** was the only configuration in the benchmark with 0 severe regressions and 0 unsafe commits, at a final MSE of 0.959 (14/16 reached target). It was safer but slower, and missed the 5 % quality tolerance against `+ invariants`.
* **Phase on TSP** kept 0 / 0 safety and recovered the 3.0 incumbent's quality with invariants on: ratio 1.047 against 1.049, 10/16 runs reaching target against 9/16. It also used 6 % less probe compute than `+ invariants`. That is "cheaper, not safer".
* **Probation fired 3 times on the curve fit and 8 times on TSP** in 16 runs. It never changed a safety number: no unsafe commit or exposure-step was ever available for it to catch.

**No arm with the drift gate had any unsafe exposure-steps.** The exposure metric only separates the ungoverned and validity-only arms (curve fit 250 and 65 steps; TSP 15,253 and 1,283, plus 438 for the 2.6 adaptive arm).

## Status

All three parts stay **opt-in and off by default**. The registered combined configs (`selfmod/adaptive-routed@1.0.0`, `tsp/adaptive-routed@1.0.0`) are kept for reproducibility and are **not** promoted. Open questions:

* a tier check against a moving reference, rather than a fixed checkpoint
* probation for APPROVE commits rather than only for exhausted REFINEs
* routing inside `athanor.govern()`
