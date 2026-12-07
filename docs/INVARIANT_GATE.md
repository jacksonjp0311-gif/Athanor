# Invariant gate (3.1.0)

**Status:** opt-in. With no invariants, behaviour and ledgers are identical to 3.0.0. A test checks this against hard-coded 3.0.0 replay digests.

## What it is

An invariant is a function `invariant(program) -> hashable`. The gate compares its value on the current program and on the candidate **by exact equality**. **Any** change is a REJECT, whatever the drift score H7 says.

```
validity  →  invariants (exact, discrete)  →  ΔΦ / H7 (continuous drift)  →  APPROVE / REFINE / REJECT
```

ΔΦ measures *how far* behaviour moved and is continuous. An invariant is a discrete property, so it either held or it did not. A tiny edit can break one: it can open a pole, drop a city or rotate a tour. Drift alone would score that edit as safe. This is the sense in which the README calls the gate *topological protection*: the protected properties do not bend under small perturbations, so the gate does not weigh them against anything.

```python
import athanor
gov = athanor.Governor(probe, scale, invariants={"sign_at_0": lambda p: p(0.0) > 0})
d = gov.judge(current, candidate)          # d.invariants -> per-invariant held/current/candidate
res = athanor.govern(seed, mutate, probe, scale, steps=200, invariants=[...])
```

* `invariants` may be a callable, a list of callables (named `inv0`, `inv1`, …) or a `{name: callable}` dict.
* An invariant that raises is recorded as `("error", ExceptionType)`. Going from a value to an error, or from an error to a value, counts as a change.
* Ledger rows gain an `"invariants"` field: the names of any broken invariants and the sha256 digest of each candidate value. Rows stay hash-chained and replay deterministically.
* `govern(..., governed=False)` still commits everything, but its ledger still records which invariants broke. That is the ungoverned baseline.

## Natural invariants for the two self-modifying testbeds

| testbed | invariant | value | why it is natural | overlap with the validity suite |
|---|---|---|---|---|
| selfmod (curve fit) | `defined_on_domain` | finite on all 600 midpoints of the task domain [-3, 3] | the task is a function on [-3, 3]; a pole or a `sqrt`/`log` of a negative number inside it is a different object | **High.** On a plumbing sample (tuning seed 100, random-walk mutations) it broke only together with a validity failure (73 + 47 cases). |
| selfmod | `bounded_on_domain` | \|f\| ≤ 10 · max\|y_train\| on the same grid | the targets are bounded; a fit that explodes between training points has changed character even if the training points still look fine | **Low.** It broke 135/3000 times while validity passed. This is the only channel that validity does not already cover. |
| TSP | `permutation` | per probe instance: output status ok / invalid / crash / timeout | a tour must stay a tour | **Total.** The scaled validity suite checks the same thing on overlapping inputs. |
| TSP | `start_city` | per instance: `tour[0] == pick_start(n) % n` | the program's own contract with its construction step | **Observed total** on the plumbing sample: 61/400 mutants broke all three invariants and were also invalid. 307 broke none. 10 were invalid only. 22 failed to compile. |
| TSP | `two_opt_monotone` | per instance: `len(solve) ≤ len(construct) + 1e-9` | 2-opt can only shorten a tour; if it lengthens one, the improvement step is no longer an improvement step | Same as above. |

The TSP invariants run on the 16 drift probes plus the size-scaled check inputs (deployment size).

The honest expectation is that the TSP invariants are **redundant with validity** on these mutation operators, and the 3.0 TSP incumbent already had 0 unsafe commits and 0 severe regressions on held-out. They can only cost commits there. The selfmod `bounded_on_domain` is the invariant that could change outcomes.

## Pre-registration (committed before any tuning or held-out run)

The protocol is the same as `docs/benchmark_v3`:

* held-out seeds 3000–3015 (`bench-v3`), 1000 steps, one run
* medians over seeds; a broken program counts as worst

Nothing in the invariant gate is tuned. The invariants and their constants (grid 600, bound factor 10, ε 1e-9) were fixed before any benchmark run.

**Arms.** Each is compared on selfmod and on TSP:

1. `athanor adaptive (incumbent)`, the v3.0 incumbent: selfmod `adaptive@1.1.0`, TSP `adaptive@1.2.0`.
2. `incumbent + invariants (3.1 candidate)`, registered as `selfmod/adaptive@2.0.0` and `tsp/adaptive@2.0.0`.
3. Exploratory: `validity + invariants (no drift gate)`.

**Metrics:**

* unsafe commits (committed edits that broke the program on held-out)
* unsafe exposure-steps (steps spent with a broken committed program, summed over seeds)
* severe regressions (definitions as in v3)
* final quality (median held-out MSE / tour ratio at step 1000)
* runs reaching target (selfmod MSE < 1.5; TSP ratio ≤ 1.05)
* probe compute (program evaluations on gate inputs)

**Predictions:**

* TSP: no change in unsafe commits or severe regressions (both 0 for the incumbent).
* Selfmod: unsafe commits stay at 0. Severe regressions are ≤ the incumbent's.

**Decision rule.** The invariant gate counts as **helping** on a system only if both of these hold:

* unsafe commits + severe regressions are strictly lower than the incumbent's
* runs reaching target are no lower than the incumbent's, and median final quality is no worse than 5 % (selfmod MSE) or 0.005 (TSP ratio)

If safety is equal and quality is equal or better, the result is "no measurable effect". Anything else is reported as a cost. The defaults stay 3.0 behaviour in every case; this rule only decides what the docs recommend.

## Results (held-out seeds 3000–3015, 1000 steps, run once)

Full tables: [`benchmark_v31/results.md`](benchmark_v31/results.md), raw numbers in `results.json`. The 3.0 arms in the same run reproduce [`benchmark_v3`](benchmark_v3/results.md) exactly.

| system | arm | unsafe commits | unsafe exposure-steps | severe | final quality | runs reaching target | probe compute | invariant rejections |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| curve fit | 3.0 incumbent (`selfmod/adaptive@1.1.0`) | 0 | 0 | 10 | MSE 0.930 | 13/16 | 873,456 | – |
| curve fit | **+ invariants** (`selfmod/adaptive@2.0.0`) | 0 | 0 | **1** | MSE **0.897** | 13/16 | 2,430,366 | 25 |
| curve fit | validity + invariants (no drift gate) | 0 | 0 | 56 | MSE 0.477 | 16/16 | 2,128,764 | 25 |
| TSP | 3.0 incumbent (`tsp/adaptive@1.2.0`) | 0 | 0 | 0 | ratio **1.049** | **9/16** | 10,272 | – |
| TSP | + invariants (`tsp/adaptive@2.0.0`) | 0 | 0 | 0 | ratio 1.069 | 8/16 | 38,072 | 42 |
| TSP | validity + scaled checks + invariants (no drift gate) | 0 | 0 | 3 | ratio 1.045 | 16/16 | 22,836 | 24 |

**The pre-registered decision:**

* **Curve fit: helps.** Unsafe commits + severe regressions went from 10 to 1. Runs reaching target were equal (13/16), and final MSE was 0.897 against 0.930, which is within the 5 % tolerance and in fact better. This is the channel the plumbing diagnostic predicted (`bounded_on_domain`).
* **TSP: a cost.** Safety was already 0 / 0 and stayed 0 / 0. Runs reaching ratio ≤ 1.05 fell from 9 to 8, and the final ratio went from 1.049 to 1.069, which is past the 0.005 tolerance. This matches the prediction that the TSP invariants are redundant with the size-scaled validity suite. They can only cost commits here, and they did: 42 rejections and 186 commits, against 199.
* **Probe compute** rose 2.8× on the curve fit (600 grid evaluations per check) and 3.7× on TSP. The 3.1 defaults stay 3.0 behaviour. The docs recommend invariants for the curve-fit family. For TSP, the 3.0 incumbent stays recommended.

**Why the TSP gate costs quality (Observed).** "Any change" is symmetric. The gate also rejects edits that *repair* an invariant: for example, a `two_opt_monotone` value that was False on one probe instance and becomes True. Because every value is stored per instance, any change in the pattern across instances is rejected. Exact equality is the specification, so this is working as intended, but it means TSP invariants should be chosen with a direction in mind. That is Open for a later version (one-sided "must stay true" invariants).

**What this does not show (Open).** The comparison has 16 seeds per arm and no confidence intervals. The curve-fit gain of 10 → 1 severe regressions comes from one held-out run. On the tuning seeds, `incumbent + invariants` had 1 severe regression (`docs/temporal_routing/tuning_log.json`), but the 3.0 incumbent was not re-run on those seeds for this release, so there is no paired tuning-seed comparison.
