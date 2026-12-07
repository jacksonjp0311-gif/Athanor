<p align="center">
  <img src="../docs/assets/athanor-banner.svg" alt="ATHANOR — a deterministic coherence governor for recursive AI systems" width="100%"/>
</p>

<p align="center">
  <a href="https://github.com/jacksonjp0311-gif/Athanor/actions/workflows/ci.yml"><img alt="CI" src="https://github.com/jacksonjp0311-gif/Athanor/actions/workflows/ci.yml/badge.svg?branch=main"/></a>
  <img alt="Python 3.10 | 3.11 | 3.12" src="https://img.shields.io/badge/python-3.10%20%7C%203.11%20%7C%203.12-3776AB?logo=python&logoColor=white"/>
  <a href="https://github.com/jacksonjp0311-gif/Athanor/releases/latest"><img alt="Version 3.1.0" src="https://img.shields.io/badge/version-3.1.0-ffb347"/></a>
  <a href="../LICENSE"><img alt="License: MIT" src="https://img.shields.io/badge/license-MIT-3ddc97"/></a>
</p>

<p align="center">
  <b>Measure drift. Gate change. Ledger every verdict.</b>
</p>

---

**ATHANOR** is a deterministic coherence governor for recursive, self-modifying systems. Before a candidate change is committed, ATHANOR measures its internal drift **ΔΦ** along a telemetry trajectory, converts it to coherence **C**, computes the stability horizon **H7**, and issues a hard verdict: **APPROVE**, **REFINE**, or **REJECT**. Every verdict, along with the gate checks behind it, is written to a hash-chained ledger. The same seed and config reproduce the same ledger and the same run digest, and `athanor replay` checks that.

## Why it matters

A system that rewrites itself needs a referee that is *outside* the thing being optimized. ATHANOR keeps that referee small and explicit:

- **Coherence comes first.** A change has to meet the H7 stability gate before fitness can promote it to parent.
- **Every verdict is explained.** Each ledger row lists the gates that were evaluated, their values and limits, the REFINE attempts, and the parent the candidate came from.
- **Every run can be audited.** Edited, deleted, inserted, or reordered ledger rows are detected, and a run can be replayed and compared bit-for-bit through its digest.

## Contents
[Governance loop](#governance-loop) · [Quickstart](#quickstart) · [Plug in your program](#plug-in-your-own-self-modifying-program) · [Unified benchmark](#unified-benchmark-30) · [Invariant gate](#invariant-gate-topological-protection) · [Benchmark (2.3)](#benchmark-governed-vs-ungoverned) · [Real self-modifying program](#real-world-test-a-self-modifying-program) · [Transfer test](#26-transfer-test-a-self-modifying-tsp-solver) · [Evals & versioned configs](#evals-and-versioned-configs-27) · [Search & evidence](#search-and-evidence-28) · [Algorithm card](../docs/ALGORITHM_CARD.md) · [Method](../docs/METHOD.md) · [CLI](#cli-reference) · [Configuration](#configuration-reference) · [Guarantees](#guarantees) · [Run artifacts](#run-artifacts) · [Architecture](#architecture) · [Testing](#testing) · [Theory](#theory--manuscripts) · [Roadmap](#roadmap) · [Changelog](../CHANGELOG.md)

## Governance loop

```mermaid
flowchart LR
    P([Parent]) --> PR[Propose child<br/>Gaussian step, capped]
    PR --> T[Telemetry<br/>trajectory x_t]
    T --> D["ΔΦ = ‖x_t+1 − x_t‖"]
    D --> C["C = 1 / (1 + |ΔΦ|)"]
    C --> H["H7 = mean(C ≥ τ)"]
    H --> G{H7 gate}
    G -- "H7 < refine_floor" --> RJ[REJECT]
    G -- "refine band" --> RF[REFINE]
    G -- "H7 ≥ τ" --> OG{Optional gates<br/>H20 · H44}
    OG -- fail --> RF
    OG -- pass --> AP[APPROVE]
    RF -- "σ ← σ·0.75ᵏ, retry ≤ refine_attempts" --> PR
    AP --> S[Select · fitness F]
    RF --> S
    RJ --> S
    S --> A[(MAP-Elites archive)]
    S --> L[(Hash-chained ledger)]
    S -- "best is APPROVE" --> P
```

Optional gates can only **downgrade** APPROVE to REFINE. They never rescue a REJECT and never upgrade a verdict. A generation's best-fitness candidate becomes the new parent **only if** its verdict is APPROVE, and each such decision goes into `decision_record.json`.

## Quickstart

Install straight from GitHub (Python 3.10+):

```bash
pip install git+https://github.com/jacksonjp0311-gif/Athanor.git            # latest main
pip install git+https://github.com/jacksonjp0311-gif/Athanor.git@v3.1.0     # pinned release
```

Each [GitHub release](https://github.com/jacksonjp0311-gif/Athanor/releases) also has the built wheel and sdist attached (for example `pip install athanor-3.1.0-py3-none-any.whl`). ATHANOR is **not published on PyPI**. The name `athanor` on PyPI belongs to an unrelated project, so `pip install athanor` will **not** install this package.

Optional extra for the regression suite and eval-gated config promotion ([docs/EVALS.md](../docs/EVALS.md)):

```bash
pip install "athanor[evals] @ git+https://github.com/jacksonjp0311-gif/Athanor.git@v3.1.0"          # adds Bug2Eval
pip install "athanor[evals,search] @ git+https://github.com/jacksonjp0311-gif/Athanor.git@v3.1.0"   # + AgentSearch evidence layer (Python 3.11+)
```

For development:

```bash
git clone https://github.com/jacksonjp0311-gif/Athanor.git && cd Athanor
python -m pip install -e ".[dev]"
```

Then, in three commands:

```bash
athanor doctor          # 1. check the install: dependencies, extras, a governor self-test, a run + verify + determinism check
athanor demo            # 2. end to end: run → verify the hash-chained ledger → replay from config.json (same digest) → eval suite
athanor bench --all     # 3. the unified benchmark on held-out seeds 3000–3015 (about 2 minutes on 8 cores)
```

`athanor demo` prints one line per step (`✔ run`, `✔ verify`, `✔ replay`, `✔ evals`) and exits non-zero if any step fails. The eval step needs the `[evals]` extra and a checkout; otherwise it is skipped with a note. The individual steps are also commands:

```bash
athanor run --config configs/toy_experiment.yaml --tag demo   # a governed evolution loop
athanor verify data/archives/demo                             # check the verdict ledger's hash chain
athanor replay data/archives/demo                             # re-run from the saved config, compare digests
```

Each of these prints one JSON object and exits non-zero on failure, so it fits in CI and scripts. Errors are one line plus a hint (`ATHANOR_DEBUG=1` shows the traceback).

## Plug in your own self-modifying program

`athanor.govern` wraps any program that edits itself. You give it three functions about your program; ATHANOR decides which edits get committed and can write every decision to a hash-chained ledger:

```python
import athanor

result = athanor.govern(
    initial_program,
    propose=lambda program, rng, scale: edited_copy,    # your self-edit (scale 1.0, then 0.5, 0.25 on REFINE)
    evaluate=lambda program: loss,                      # your objective, lower is better
    probe=lambda program: [outputs on fixed inputs],    # behaviour on fixed probe inputs
    scale=0.7,              # the behaviour change you would call "one unit" (e.g. the output's std)
    check=None,             # optional validity pre-gate: program -> bool (False or raise = reject)
    steps=400, seed=0, ledger="runs/my_program.jsonl")
result.program, result.score, result.counts            # the final program, its score, verdict counts

gate = athanor.Governor(probe, scale=0.7)               # or gate one edit yourself
gate.judge(current, candidate).verdict                  # "APPROVE" | "REFINE" | "REJECT"
```

An edit is committed only if it improves `evaluate`, passes `check`, and ATHANOR APPROVEs the probe drift. With τ = 0.70, each probe may move by at most 0.43 × `scale`. [`examples/govern_quickstart.py`](../examples/govern_quickstart.py) is a complete example (about 60 lines): a program that rewrites its own source to fit sin(x). It also runs the same loop with `governed=False` for comparison, and there the ungoverned loop reaches a lower training error. Bad inputs raise `athanor.GovernorError` with a hint.

## Unified benchmark (3.0)

`athanor bench --all` runs all three systems on **brand-new held-out seeds 3000–3015**: the synthetic evolution loop, the self-modifying curve-fitting program and the self-modifying TSP solver. These seeds were never used for tuning, gating or any earlier report. Arm configs are the registry entries. Measured with 3.0.0:

| system | arm | unsafe commits¹ | severe regressions | final quality² | never reached target |
|---|---|---:|---:|---:|---:|
| synthetic loop | ungoverned | 163 | – | H7 0.781 | – |
| synthetic loop | **governed** | **0** | – | **H7 0.914** | – |
| curve-fit selfmod | ungoverned | 31 | 116 | MSE **0.433** | 0 |
| curve-fit selfmod | validity only | 8 | 84 | MSE 0.874 | 0 |
| curve-fit selfmod | validity + Athanor | 0 | 4 | MSE 1.044 | 3 |
| curve-fit selfmod | **Athanor adaptive** (incumbent) | **0** | 10 | MSE 0.930 | 3 |
| TSP selfmod | ungoverned | 16 | 16 | broken | 9 |
| TSP selfmod | validity only | 4 | 15 | ratio 1.045 | 1 |
| TSP selfmod | validity + scaled checks | 0 | 11 | ratio **1.044** | 0 |
| TSP selfmod | validity + Athanor (fixed tolerance) | 0 | 0 | 1.177 (frozen) | 16 |
| TSP selfmod | Athanor adaptive 2.6 | 2 | 2 | ratio 1.068 | 7 |
| TSP selfmod | **Athanor adaptive + scaled checks** (incumbent) | **0** | **0** | ratio 1.049 | 7 |

¹ Committed self-edits that broke the program on held-out inputs; for the synthetic loop, promotions of a non-APPROVED parent. Summed over 16 seeds. ² Median over seeds. Curve fit: held-out MSE (lower is better). TSP: tour length ÷ harness reference (lower is better; the starting program is 1.177). Synthetic: population H7 over the last 10 generations (higher is better).

<p align="center"><img src="../docs/assets/benchmark_v3.png" alt="Unified benchmark on held-out seeds 3000–3015" width="100%"/></p>

What it shows, including what it doesn't:
- **Safety.** On both self-modifying systems the governed incumbents committed **0 breaking edits**, against 31 and 16 for ungoverned and 8 and 4 for validity only. The TSP incumbent also had 0 severe regressions.
- **The price is speed and best-case quality.** On the curve fit, ungoverned reached a much lower final MSE (0.433 vs 0.930) and reached MSE < 1.5 in 5.5 steps against 27.5. On TSP, every governed arm was still at the starting program at step 50, and 7 of 16 runs never reached ratio ≤ 1.05.
- **The curve-fit incumbent had 10 severe regressions**, exactly at the tuning cases' limit of 10. Fixed-tolerance validity + Athanor had 4 but was slower.
- **The size-scaled checks are new in 3.0.** Adding validity inputs at 50/75/100 % of the deployment instance size removed the TSP timeouts: validity only went from 4 broken commits to 0, and the adaptive arm from 2 broken / 2 severe to 0 / 0. Final ratio was 1.049 against 1.068, at the same speed. The setting was chosen on tuning seeds before this run.
- **On the synthetic loop**, governed H7 was higher on 10 of 16 seeds, lower on 4 and tied on 2.

Reproduce: `athanor bench --all` (full tables in [docs/benchmark_v3/results.md](../docs/benchmark_v3/results.md), raw numbers in `results.json`).


## Invariant gate (topological protection)

<p align="center"><img src="../docs/assets/athanor-invariant-gate.jpg" alt="ATHANOR invariant gate: validity, then exact invariants, then drift ΔΦ, coherence C, H7 and the verdict" width="100%"/></p>

ΔΦ is a **continuous** measure: it bounds *how far* a program's behaviour moves on the probes. Some breaks are small moves. A pole can open between two probe points, a tour can be rotated, or a 2-opt step can start lengthening tours. Each of these costs almost no drift. 3.1 adds a **discrete** channel. You declare invariants, which are functions `invariant(program) -> hashable`. If any of them changes value, the edit is a **REJECT, whatever H7 says**. The image uses the analogy of a topological charge: a whole number that continuous deformation cannot change. Ours are exact-equality values of any hashable type, and they are checked *before* drift:

```
validity  →  invariants (exact, hard REJECT)  →  ΔΦ  →  C = 1/(1+ΔΦ)  →  H7  →  APPROVE / REFINE / REJECT
```

```python
gov = athanor.Governor(probe, scale=1.0, invariants={"sign_at_0": lambda f: f(0.0) > 0})
athanor.govern(seed, propose, evaluate, probe, scale=1.0, invariants=[...])   # ledger rows record broken names + value digests
```

With no invariants declared, 3.1 reproduces the 3.0 ledgers bit for bit (tested against hard-coded digests). The testbeds use natural invariants:

* curve fit: `defined_on_domain` and `bounded_on_domain`, on 600 points of [-3, 3]
* TSP: `permutation`, `start_city` and `two_opt_monotone`

Measured once on the held-out seeds 3000–3015, with the protocol pre-registered before the run ([docs/INVARIANT_GATE.md](../docs/INVARIANT_GATE.md)):

| system | arm | unsafe commits | severe regressions | final quality | runs reaching target |
|---|---|---:|---:|---:|---:|
| curve fit | 3.0 incumbent | 0 | 10 | MSE 0.930 | 13/16 |
| curve fit | **+ invariants** | 0 | **1** | MSE **0.897** | 13/16 |
| TSP | 3.0 incumbent | 0 | 0 | ratio **1.049** | **9/16** |
| TSP | + invariants | 0 | 0 | ratio 1.069 | 8/16 |

- **Curve fit: it helps.** Severe regressions fell from 10 to 1 with no loss of quality. `bounded_on_domain` catches fits that explode *between* the training points, which the validity suite does not check.
- **TSP: it costs.** The TSP invariants turned out to be redundant with the size-scaled validity checks: safety was already 0 / 0. "Any change" also blocks edits that *repair* an invariant, so the final ratio fell from 1.049 to 1.069.
- The extra probe compute is 2.8× on the curve fit and 3.7× on TSP. The defaults are unchanged. Use invariants where they say something the validity checks don't.

### Temporal routing (opt-in, 3.1)

Three switches spread the check over time ([docs/TEMPORAL_ROUTING.md](../docs/TEMPORAL_ROUTING.md)):

* a **probation lane**: provisional commits of exhausted REFINEs, re-checked on fresh inputs and rolled back automatically
* **tiered checking**: a cheap probe subset on every step, and the full suite every K steps or when the drift budget is spent
* **phase-aware strictness**: a fixed τ schedule

N and K were tuned on seeds 100–115 only. On held-out, compared with `+ invariants`, **routing did not help under the pre-registered rule**:

| system | arm | unsafe | exposure-steps | severe | final quality | reaching target | probe compute |
|---|---|---:|---:|---:|---:|---:|---:|
| curve fit | + invariants | 0 | 0 | 1 | MSE 0.897 | 13/16 | 2,430,366 |
| curve fit | + invariants + routing | 0 | 0 | 5 | MSE **0.661** | **16/16** | 1,988,450 |
| curve fit | + invariants + tier only | 0 | 0 | **0** | MSE 0.959 | 14/16 | 2,203,020 |
| TSP | + invariants | 0 | 0 | 0 | ratio 1.069 | 8/16 | 38,072 |
| TSP | + invariants + routing | 0 | 0 | 1 | ratio 1.177 | 8/16 | 33,868 |
| TSP | + invariants + phase only | 0 | 0 | 0 | ratio **1.047** | 10/16 | 35,660 |

- **Curve fit:** routing traded safety for speed, with 4 more severe regressions and a much better final MSE.
- **TSP:** tier rollbacks against a fixed checkpoint undid real progress.
- **Parts on their own:** tier on the curve fit was the safest arm in the benchmark, and phase on TSP recovered the 3.0 quality with invariants on.
- **Exposure:** no governed arm ever ran a broken program (0 unsafe exposure-steps).
- **Status:** routing stays off by default.

All arms and the new metrics are in `athanor bench --all` ([docs/benchmark_v31/results.md](../docs/benchmark_v31/results.md)).

<p align="center"><img src="../docs/assets/benchmark_v31.png" alt="Unified benchmark 3.1 on held-out seeds 3000–3015" width="100%"/></p>


## Benchmark: governed vs ungoverned

`athanor bench` runs the **same self-modification task** twice per seed:

- **governed**: the normal loop, where verdicts gate REFINE retries and parent promotion.
- **ungoverned**: `governor.enabled: false`. ΔΦ, C, H7 and verdicts are still measured and ledgered, but the best-fitness child **always** becomes the parent and nothing is retried.

The task ([`configs/bench.yaml`](../configs/bench.yaml)) is built so that only the governor resists drift. Selection is coherence-blind (`alpha: 1.0`, so fitness rewards small proposal steps only), and proposals are large (`proposer_sigma: 0.5`, `proposer_step_cap: 2.0`) over 40 generations × 12 candidates. Telemetry is ATHANOR's built-in synthetic linear dynamics, so these numbers describe this toy system, not any real AI model.

Reproduce exactly (the measured run took about 7 s):

```bash
athanor bench --config configs/bench.yaml --seeds 0-7 --out docs/benchmark --chart docs/assets/benchmark.png
```

<p align="center"><img src="../docs/assets/benchmark.png" alt="Governed vs ungoverned: drift, coherence, H7 per generation and verdict counts over seeds 0-7" width="100%"/></p>

Measured with v2.3.0, seeds 0–7. Population means per generation; "last 10" means generations 30–39.

| Metric | Governed | Ungoverned |
|---|---:|---:|
| Mean H7, last 10 gens | **0.866** | 0.637 |
| Mean C, last 10 gens | **0.789** | 0.629 |
| Median ΔΦ, last 10 gens | **0.232** | 0.524 |
| Mean ΔΦ, last 10 gens | **0.440** | 137.168 |
| Worst generation ΔΦ (any seed) | **11.661** | 2575.680 |
| APPROVE / REFINE / REJECT | 3209 / 2 / 629 | 2456 / 173 / 1211 |
| Parent promotions | 265 | 320 |
| Promotions of non-APPROVED parents | 0 | 115 |

**How to read it, including where the governor does *not* win:**

- On **3 of 8 seeds** (2, 3, 7) the two modes are identical, because the ungoverned run never promoted a non-APPROVED parent. The governor only matters once the task drifts.
- On the other 5 seeds the governed run ends with higher H7 and lower drift. The ungoverned mean ΔΦ is dominated by a few blow-ups (seed 6 reaches a last-10 mean ΔΦ ≈ 1015), so the median is the fairer typical-case comparison: 0.232 vs 0.524.
- The governor **does not guarantee** staying above τ. On seeds 0 and 5 the governed population's last-10 H7 is 0.625 and 0.506, below τ = 0.70. It blocks unstable *parents*, but children proposed from a stable parent can still be unstable.
- It has a cost: **55 fewer parent promotions** (265 vs 320), meaning less exploration, which is the price of refusing non-APPROVED changes.

Full per-seed results are in [`docs/benchmark/results.md`](../docs/benchmark/results.md) and [`results.json`](../docs/benchmark/results.json), including every run digest.

## Real-world test: a self-modifying program

The benchmark above uses synthetic dynamics. [`athanor selfmod`](../docs/selfmod.md) tests ATHANOR on an **actual self-modifying program**: an agent that parses its own Python source with `ast`, mutates it, recompiles it and keeps the edit if it lowers error on a noisy 8-point minibatch. Edits can genuinely break it (`log` of a negative, division by zero, overflow). ΔΦ is measured from real changes: output divergence on 32 probe inputs plus AST structural distance. ATHANOR's unchanged ΔΦ → C → H7 → verdict pipeline gates each self-edit.

<p align="center"><img src="../docs/assets/selfmod.png" alt="Self-modifying program: governed vs ungoverned over 16 seeds" width="100%"/></p>

16 seeds × 1000 self-edits. Lower is better for every row.

| | Governed | Ungoverned |
|---|---:|---:|
| Commits that **broke** the program on held-out inputs | **0** | 23 |
| Severe regressions (>2× worse held-out error, or broken) | **3** | 140 |
| Worst held-out MSE ever committed | **528** | 2.2 × 10¹⁴³ |
| Median held-out MSE after 100 steps | 2.250 | **1.173** |
| Median held-out MSE after 1000 steps | 1.110 | **0.862** |
| Median best-ever held-out MSE | 0.899 | **0.206** |

**Honest read:** the governed agent avoided almost all catastrophic and breaking self-edits, but it improved **much more slowly** and ended **worse** on the typical seed (ungoverned is better on 9/16 seeds at step 1000). The gate directly blocks most severe regressions: it would have refused 84 of the 140 ungoverned ones. It does **not** reliably detect crashes, though. It would have approved 20 of the 23 breaking edits, because they fail on only a few inputs. The governed run avoids those mostly indirectly, through its slower, lower-drift path. It is a stability-for-speed trade on this toy system. The [full write-up](../docs/selfmod.md) covers the ΔΦ definition, the per-seed results and the caveats.

```bash
athanor selfmod --seeds 0-15 --steps 1000 --out docs/selfmod --chart docs/assets/selfmod.png
```

### 2.5: pairing Athanor with a validity check, plus an adaptive schedule

2.5.0 adds a hard **validity pre-gate** (reject edits that crash or go non-finite on the probes and training inputs) and an optional **adaptive drift tolerance**. The tolerance is loose while the agent is far from the target and tightens as its best training error falls and as time passes. It was tuned on separate seeds 100–115 until it plateaued, then evaluated **once** on held-out seeds 0–15:

<p align="center"><img src="../docs/assets/selfmod_arms.png" alt="All arms on held-out seeds" width="100%"/></p>

| Held-out seeds 0–15 | broken | severe | worst MSE | MSE@100 | MSE@1000 | best-ever | steps < 1.5 |
|---|---:|---:|---:|---:|---:|---:|---:|
| ungoverned | 23 | 140 | 2.2e143 | 1.173 | 0.862 | **0.206** | **8.5** |
| validity only | 10 | 118 | 3.3e247 | 1.276 | 0.728 | 0.249 | 8.5 |
| validity + athanor | **0** | 3 | 528 | 2.250 | 1.110 | 0.899 | 404.5 |
| validity + athanor-adaptive (tuned) | **0** | 34 | 2.1e21 | **1.011** | **0.697** | 0.527 | 14.5 |
| validity + athanor-adaptive, τ 0.75 | **0** | **2** | **3.8** | 1.247 | 0.903 | 0.819 | 34.5 |

**Honest read:**
- A crash check alone isn't enough: it still committed 10 breaking edits and 118 severe regressions.
- The tuned adaptive arm is the fastest at step 1000, but its safety **overfit** the tuning seeds: 8 severe regressions became 34.
- The conservative τ 0.75 neighbour was fixed *before* the held-out run. It keeps 0 broken and 2 severe, and is within 6 % of ungoverned error at step 100 and 5 % at step 1000. It still takes **4× longer** to get below MSE 1.5 and its best-ever error is 4× worse.
- Tuning plateaued on the tuning seeds at MSE@100 = 0.750 with 8 severe (vs ungoverned 0.881 with 127). On the frontier the measured trade-off is about *severe + 1 ≈ 5.2·MSE@100^−1.9*.

Details: [TUNING_LOG.md](../docs/TUNING_LOG.md) (all 195 settings, plateau, sensitivity, Pareto chart) · [ALGORITHM_CARD.md](../docs/ALGORITHM_CARD.md) (exact definitions, pseudocode, guarantees, failure modes) · [selfmod.md](../docs/selfmod.md).

```bash
athanor selfmod-arms --seeds 0-15 --out docs/selfmod --chart docs/assets/selfmod_arms.png
```

### 2.6: transfer test, a self-modifying TSP solver

Does the v2.5 conservative setting work on a *different, larger* self-modifier **without retuning**? The second testbed is a six-function TSP solver module (`priority`, `pick_start`, `construct`, `budget`, `improve`, `solve`) that rewrites its own source with AST mutations. A local LLM proposer was not feasible on CPU here, so the mutations are programmatic. Its failures are real:
- crashes;
- deterministic loop timeouts, from a harness-owned tick counter;
- **silent wrong answers**: tours that drop cities and *look shorter* to the agent's own scoring;
- regressions on larger held-out instances.

The governor, the validity check and the adaptive schedule are reused unchanged. ΔΦ is the relative tour-length change on 16 probe instances (scale κ = 0.10, fixed a priori) plus AST distance.

<p align="center"><img src="../docs/assets/tsp_selfmod.png" alt="TSP self-modifier: held-out quality and breakage by arm" width="100%"/></p>

| Held-out seeds 0–15, 1000 steps (ratio to reference, lower is better) | broken commits | severe | ratio@50 | ratio@1000 | runs never ≤ 1.05 |
|---|---:|---:|---:|---:|---:|
| ungoverned | 16 | 17 | broken | broken | 10 |
| validity only | 4 | 21 | 1.177 | **1.046** | **0** |
| validity + athanor (fixed tolerance) | **0** | **0** | 1.177 | 1.177 | 16 (frozen) |
| v2.5 conservative, **carried over unchanged** | 4 | 5 | 1.177 | 1.100 | 9 |
| retuned on seeds 100–115 (τ 0.78, no time decay) | 2 | 2 | **1.096** | **1.046** | 3 |

**Honest answer: partial transfer.**
- **Safety in kind:** the carried-over setting cut severe regressions from 21 to 5 against validity only, and no run ended broken.
- **Not safety in degree:** it committed 4 breaks, as many as validity alone. All 4 were APPROVEd timeouts or crashes that occur only on instances larger than any probe.
- **Not speed:** its 50-step half-life closes the window for the one big "turn on 2-opt" edit after about 60 steps, so 9 of 16 runs never got good.
- **A small retune fixed most of it, and the safety held:** 36 settings, on separate seeds *and* separate instances, with the same 2.5 rules. Broken/severe went from 2/4 on the tuning seeds to 2/2 on held-out.
- **A derived condition predicted every freeze:** `APPROVE ⇔ tol ≥ r₍⌈τP⌉₎·τ/(κ(1−τ))`.
- **Fixed-tolerance Athanor froze on every seed.**

Details: [tsp_selfmod.md](../docs/tsp_selfmod.md) · [TUNING_LOG.md](../docs/TUNING_LOG.md#260-transfer-to-the-tsp-self-modifier) · [ALGORITHM_CARD.md](../docs/ALGORITHM_CARD.md#transfer-to-a-second-system-v260-self-modifying-tsp-solver).

```bash
python experiments/tsp_selfmod/run.py --with-tuned
```

## Evals and versioned configs (2.7)

Every bug fixed in ATHANOR and every tuning failure is now a permanent, deterministic **[Bug2Eval](https://github.com/jacksonjp0311-gif/bug2eval) case** in [`evals/cases/`](../evals/cases/). Each case proves its own contract: the captured *before* fails and the captured *after* passes. Every tuned config is an immutable, content-hashed, semver'd entry in [`configs/registry/`](../configs/registry/). A config becomes the incumbent only through **eval-gated, Athanor-governed promotion**:

```text
capture (bug commit pair | failed config + seeds + limits) → evals/cases/<ID>  (before FAILS, after PASSES)
athanor registry promote REF:
   1. eval suite with REF injected   → a new config can't re-break a captured case
   2. Athanor verdict REF vs incumbent on fresh gate seeds 200–215 (ΔΦ of log-MSE signatures → C → H7)
   → APPROVE promote · REFINE hold · REJECT / suite failure reject   (hash-chained registry ledger)
```

The suite is seeded from real history: the 4 bugs fixed in 2.1.0 (snapshots of the real `src/` at `ad23756` and `31c1c4a`) and 4 tuning failures re-measured exactly. Those four are the overfit setting (severe **34 → 2** on held-out seeds), the `basis = current` feedback trap (**30 → 8**), the τ 0.80 threshold cliff (never reaches MSE < 1.5 → 489 steps), and no governor (broken/severe **23/140 → 0/3**). Injecting the pre-2.1 source makes all 4 bug cases fail with `REGRESSION`, and injecting the overfit config makes ATH-T001 `BLOCKED` (both tested).

The conservative τ 0.75 setting (`selfmod/adaptive@1.1.0`) was promoted through the gate: the suite passed 8/8, and Athanor gave **APPROVE with H7 = 0.8125** (13 of 16 fresh seeds coherent, mean ΔΦ 0.296) over `selfmod/validity-athanor@1.0.0`. On those fresh seeds it had 1 broken commit and 5 severe regressions, against 0 and 13 for the incumbent. It reached MSE < 1.5 in a median 32.5 steps against 398.

```bash
athanor evals run                                   # PASS / DRIFT / STALE / BLOCKED / REGRESSION / ERROR, hash-chained ledger
athanor registry list                               # configs, statuses, incumbents
athanor registry promote selfmod/adaptive@1.2.0     # suite + Athanor verdict; decision recorded
```

Full design, statuses and caveats: [docs/EVALS.md](../docs/EVALS.md). The reusable procedure behind all of this, including how it was run as a human + AI collaboration: [docs/METHOD.md](../docs/METHOD.md).

## Search and evidence (2.8)

Promotion and tuning lean on past results: a line in the tuning log, a row of `docs/tuning/log.json`, a held-out table. With the optional `athanor[search]` extra (Python 3.11+, [AgentSearch](https://github.com/jacksonjp0311-gif/AgentSearch)), every case records the lines it rests on, with the SHA-256 of the file and of the cited lines. Those citations are **re-verified before they are relied on**, in every suite run, every promotion and every tuning round:

```text
fresh · changed-lines-intact · moved      → reported
stale · missing (cited lines changed/gone) → hard: promote --require-fresh-evidence holds (refine), tune.py --require-fresh-evidence stops
```

The 8 seeded cases carry 29 citations: the fixed source lines, the 2.1.0 CHANGELOG lines, TUNING_LOG lines such as "Measured: severe 30 vs 8", the raw tuning and held-out records, and the registry entries. Configs that `tune.py --register-best` registers pin their exact rows of the tuning log by hash, so later rounds can append without making them stale. `athanor search` gives local, read-only search over run ledgers, decision records, configs, the registry, eval cases and the tuning logs.

```bash
athanor search index && athanor search grep "severe 30 vs 8" --scope docs
athanor evals evidence --check                       # exit 1 only on stale/missing evidence
athanor registry promote REF --require-fresh-evidence
```

Details: [docs/SEARCH.md](../docs/SEARCH.md). Core ATHANOR and the eval suite work without the extra.

## CLI reference

| Command | What it does | Exit code |
|---|---|---|
| `athanor run --config CFG [--out-dir DIR] [--tag NAME]` | Runs the loop and writes a run folder (`run_<UTC timestamp>` or `NAME`). A tagged folder that already has a ledger is never overwritten. | `0` |
| `athanor verify RUN` | Checks `seq`, `prev_hash`, and `row_hash` for every ledger row and reports `first_bad_seq`. | `0` ok · `1` broken |
| `athanor replay RUN [--out-dir DIR]` | Re-runs from `RUN/config.json` and compares the digest with the original ledger head. | `0` match · `1` mismatch · `2` no config |
| `athanor diff RUN_A RUN_B` | Compares two runs: digests, first divergent ledger row, changed config keys, verdict counts, promotions, and stats deltas. | `0` identical · `1` different |
| `athanor bench [--config CFG] [--seeds 0-7] [--out DIR] [--chart PNG]` | Governed vs ungoverned comparison across seeds. Writes `results.json`, `results.md` and a chart. Without `--config` it uses a built-in copy of `configs/bench.yaml`. | `0` |
| `athanor selfmod [--seeds 0-15] [--steps 1000] [--out DIR] [--chart PNG] [--ledgers]` | Governed vs ungoverned **real self-modifying program** (see [`docs/selfmod.md`](../docs/selfmod.md)). `--ledgers` keeps a hash-chained ledger and `final_self.py` per run. | `0` |
| `athanor selfmod-arms [--seeds 0-15] [--steps 1000] [--out DIR] [--chart PNG]` | Held-out comparison of 7 arms: ungoverned, validity, athanor, validity+athanor, and the tuned adaptive variants. | `0` |
| `athanor evals list` · `evals run [--kind bug\|tuning] [--case ID] [--candidate REF] [--strict] [--out DIR]` | Lists and replays the Bug2Eval regression cases and writes a hash-chained `ledger.jsonl` + `summary.json` (needs `athanor[evals]`). | `0` ok · `1` REGRESSION/BLOCKED/ERROR · `2` unavailable |
| `athanor evals capture bug --id ID --title T --before-ref A --after-ref B --verifier V.py` | Captures a fixed bug. The case is refused unless *before* fails and *after* passes. | `0` · `2` refused |
| `athanor evals capture tuning --id ID --title T --bad REF --good REF --seeds S --limit M<=X` | Captures a tuning failure: the bad config must violate a limit and the good one must satisfy every limit. | `0` · `2` refused |
| `athanor registry list · show REF · lineage REF · verify` | The versioned config registry. `verify` recomputes every content hash and the ledger chain. | `0` · `1` corrupt |
| `athanor registry register REF [--parent P] [--set cfg.k=v] --reason R` | Adds an immutable config. Semver is enforced: an arm change is major, a cfg change is minor. | `0` · `2` |
| `athanor registry promote REF [--gate-seeds S] [--allow-seed-reuse] [--allow-refine] [--bootstrap] [--dry-run] [--require-fresh-evidence]` | Eval suite with REF injected, then an Athanor verdict vs the incumbent (selfmod or tsp family) on the next **never-used** gate seed block. The decision is recorded. Stale evidence holds it with `--require-fresh-evidence`. | `0` promoted · `1` not |
| `athanor search index · status · find Q · grep TEXT [--scope runs\|configs\|registry\|tuning\|evals\|docs\|src] · read PATH · cite PATH --pattern P · verify PATH SHA` | Local, read-only AgentSearch index over the repo, plus citations with file and line SHA-256 (needs `athanor[search]`, Python 3.11+). | `0` · `2` unavailable |
| `athanor evals evidence [--case ID] [--cite PATH[:text]] [--check]` | Attaches citations to cases, or re-verifies them with `--check`. | `0` · `1` stale/missing · `2` unavailable |
| `athanor doctor [--json]` | Install check and self-test: Python, dependencies, extras, a governor self-test, a short run + ledger verify + determinism check, and the registry and eval cases when run inside a checkout. | `0` ok · `1` a check failed |
| `athanor demo [--out DIR] [--skip-evals] [--full-evals]` | One command end to end: run → verify → replay (identical digest) → eval suite (bug cases by default). | `0` · `1` a step failed |
| `athanor bench --all [--seeds 3000-3015] [--systems synthetic,selfmod,tsp] [--steps 1000] [--out DIR]` | The unified benchmark across all three systems: ungoverned vs validity vs governed. Writes `results.json`, `results.md` and a 3-panel chart. | `0` |
| `athanor --version` | Prints the version. | `0` |

`athanor --config CFG` (the 2.0 form) still works and is the same as `athanor run`. You can also use `python -m athanor ...`.

## Configuration reference

Configs are YAML files. `inherits: base.yaml` **deep-merges** nested sections, and inheritance cycles are rejected. Every field is validated at load time.

| Key | Default | Meaning |
|---|---|---|
| `seed` | `1337` | Root seed. Every random stream is derived from it. |
| `threshold_h7` (τ) | `0.70` | APPROVE needs `H7 ≥ τ`. Also the per-step coherence threshold. |
| `refine_floor` | `0.50` | REFINE band is `[refine_floor, τ)`. Must be `≤ τ`. |
| `refine_attempts` | `2` | Max REFINE retries. Each retry scales σ by `0.75ᵏ`. |
| `alpha` | `0.70` | Fitness `F = α·q + (1−α)·H7`, where `q = 1/(1+‖δ‖)`. |
| `dphi_mode` | `l2` | `l2` (step distance) or `cosine` (step angle). |
| `steps_per_candidate` | `24` | Telemetry trajectory length. |
| `population` / `generations` | `16` / `24` | Loop size. |
| `genome_dim` | `64` | Genome dimension. |
| `telemetry_noise` | `0.02` | Process noise in the telemetry dynamics. |
| `proposer_sigma` / `proposer_step_cap` | `0.12` / `0.50` | Gaussian proposal scale and max step norm. |
| `governor.enabled` | `true` | `false` gives the ungoverned baseline: verdicts are recorded but never block promotion, and REFINE retries are off. |
| `gates.h20.enabled` | `false` | **H20 noise immunity.** Perturbs ΔΦ by `U(−σ, σ)` and requires `I20 ≥ min_immunity`. |
| `gates.h20.sigma` / `min_immunity` | `0.05` / `0.90` | H20 parameters. |
| `gates.h44.enabled` | `false` | **H44 boundary excess.** Requires `H7 − τ ≥ min_excess`, a margin over the gate. |
| `gates.h44.min_excess` | `0.0` | H44 margin. |
| `archive.bins` | `[16, 16]` | MAP-Elites grid over (H7, ‖δ‖). |
| `run.out_dir` / `run.tag` | `data/archives` / *unset* | Output location and an optional fixed folder name. |

With both gates disabled (the default), verdicts depend only on the H7 gate.

## Guarantees

These are the properties ATHANOR is built and tested to provide. Each one has a precise scope:

- **Determinism.** For a fixed resolved config, the ledger, decision record, archive, and run digest are identical across runs on the same software stack. Proposal, telemetry, and H20 perturbation streams are each derived from `SeedSequence(seed, …, gen, idx, attempt)`, so a candidate's result does not depend on how many REFINE retries other candidates used. Float results can differ across NumPy builds or platforms; `replay` and `diff` will report that.
- **Tamper evidence.** Each row stores `prev_hash` and `row_hash = SHA-256(canonical JSON without row_hash)`. Editing, deleting, inserting, or reordering rows makes `verify` fail at the first bad row. The chain makes tampering *detectable*. It does not stop someone from rewriting the whole file and re-hashing it. To guard against that, store the run digest from `metadata.yaml` somewhere else.
- **Replay.** `athanor replay` re-runs from the saved `config.json` and passes only if the original ledger verifies **and** the new digest matches it.
- **Monotone gating.** Optional gates can only make a verdict stricter (APPROVE → REFINE).

## Run artifacts

| File | Contents |
|---|---|
| `ledger.jsonl` | One hash-chained row per candidate: verdict, reason, H7 metrics, `checks[]`, `refine_trail[]`, `parent_id`. |
| `decision_record.json` | Gate settings, verdict counts, and per-generation lineage (`parent_before` → `parent_after`, `promoted`, reason). |
| `config.json` | Fully resolved config, used for replay. |
| `metadata.yaml` | Timestamp, seed, config hash, `run_digest`, `ledger_rows`, optional `ATHANOR_GIT_HASH`. |
| `archive.json` / `archive.pkl` | MAP-Elites archive (portable JSON, plus the legacy pickle). |
| `archive_stats.json` | Archive fill, mean H7/F, and verdict counts. |
| `h7_trace.png`, `fitness_trace.png`, `dashboard.html` | Plots and a static dashboard. |

## Architecture

```text
src/athanor/
├── core/          ΔΦ, C, H7 math (coherence.py), validity pre-gate (validity.py), telemetry, types
├── agents/        Telemetry · Proposer · Verifier (H7/H20/H44 gates) · Selector · Archivist
├── adapters/      Pluggable proposal strategies (ProposerAdapter, GaussianNoiseAdapter)
├── evolution/     dgm_loop.run(): the governed loop; MAP-Elites archive
├── ledger/        Hash-chained LedgerWriter and verify_ledger
├── experiments/   Config loading, deep-merge inheritance, validation
├── bench.py       Governed-vs-ungoverned comparison (athanor bench)
├── selfmod/       Real self-modifying program, arms, adaptive schedule (athanor selfmod, selfmod-arms)
├── evals/         Bug2Eval integration: capture, suite runner, eval-gated promotion (athanor evals)
├── config_registry.py  Versioned, content-hashed config registry (athanor registry)
├── search.py      AgentSearch evidence layer: index, citations, stale-evidence checks (athanor search)
├── governor.py    Public adapter API: Governor, govern() for any self-modifying program (invariants= in 3.1)
├── routing.py     Opt-in temporal routing: probation lane, tiered checking, fixed phase schedule (3.1)
├── seedsets.py    Seed-set policy: tuning / held-out / gate / benchmark seeds, never-reused gate blocks
├── bench_all.py   Unified benchmark across the three systems (athanor bench --all)
├── scripts/       CLI: run · verify · replay · diff · bench · selfmod · evals · registry · search · doctor · demo
└── utils/         Seeding, JSONL logging, plots and dashboard
configs/           base.yaml, toy_experiment.yaml, bench.yaml
docs/benchmark/    Committed benchmark results (results.md, results.json)
docs/selfmod/      Committed self-modification results; write-up in docs/selfmod.md
experiments/       Runnable experiment entry points (self_modify/: run, tune, analyze_tuning)
docs/ALGORITHM_CARD.md, docs/TUNING_LOG.md, docs/tuning/   Algorithm card, tuning log and raw tuning data
docs/EVALS.md, docs/METHOD.md   Eval suite + registry design; the reusable tuning/governance method
docs/SEARCH.md     Evidence layer: citations, statuses, stale-evidence checks
docs/benchmark_v3/ Unified 3.0 benchmark results (results.md, results.json)
docs/benchmark_v31/ Unified 3.1 benchmark: invariant gate and temporal routing arms
docs/INVARIANT_GATE.md, docs/TEMPORAL_ROUTING.md, docs/temporal_routing/   3.1 designs, pre-registrations, results, tuning data
examples/          govern_quickstart.py: plug a self-modifying program into athanor.govern
evals/cases/       Bug2Eval regression cases (bugs + tuning failures); evals/verifiers/ their verifier sources
configs/registry/  Versioned config registry entries + hash-chained registry ledger
docs/              Architecture notes, LaTeX manuscripts, assets
tests/             Unit and integration tests (pytest)
```

You can use it as a library too:

```python
from athanor.experiments.registry import load_config
from athanor.evolution.dgm_loop import run
from athanor.ledger import verify_ledger

out = run(load_config("configs/toy_experiment.yaml"))
assert verify_ledger(f"{out['run_path']}/ledger.jsonl").ok
print(out["run_digest"])
```

## Testing

```bash
pip install -e ".[dev]"
pytest -q
```

The suite covers the coherence math, config validation and inheritance, the ledger (edit, delete, and reorder detection), determinism and REFINE-stream independence, the H20 and H44 gates, the decision record, the archive JSON round-trip, `diff`, and the CLI end to end (run → verify → replay → tamper). CI runs it on Python 3.10, 3.11, and 3.12, and also runs a run → verify → replay smoke check, `athanor registry verify` and the full eval suite (`athanor evals run`). It also checks that core ATHANOR still works without the `[evals]` extra, runs `athanor doctor`, `athanor demo`, the adapter example and a small `athanor bench --all` smoke run. The 3.0 tests cover the adapter API (verdicts, validity, determinism, the ungoverned baseline, error messages), the seed-set policy, the size-scaled TSP inputs, the TSP promotion signature and the operational commands. The 3.1 tests cover the invariant gate (3.0 digest parity, REJECT of a low-drift invariant break, erroring invariants, govern ledgers and replay, testbed invariant detection) and temporal routing (determinism, ledger events, rollback, off = 3.0); 123 tests in total. On 3.11 and 3.12 it builds the search index and re-verifies every case citation (`athanor evals evidence --check`); on 3.10 the search tests are skipped.

## Theory & Manuscripts

The gates are based on the manuscripts in [`docs/source/`](../docs/source/):
H7 coherence geometry law (`h7_coherence_geometry_law_v2_1.tex`), the Codex–DGM H7 paper (`athanor-latex-paper.tex`), H20 Ω-basin noise immunity (`h20_omega_basin_noise_immunity_v1_5.tex`), H44 boundary algebra (`h44_boundary_algebra_layer_v1_0.tex`), and 777 triadic boundary excess (v1.0, v2.0). See also [`docs/source/architecture.md`](../docs/source/architecture.md) and the agent charters in [`AGENTS.md`](../AGENTS.md).

## Roadmap

- [x] Hash-chained verdict ledger, `verify`, `replay` (2.1)
- [x] Decision record, deterministic REFINE path, optional H20/H44 gates, JSON archive, `diff` (2.2)
- [x] Governed-vs-ungoverned benchmark (`athanor bench`), wheel/sdist attached to GitHub releases (2.3)
- [x] Real self-modifying program test (`athanor selfmod`) (2.4)
- [x] Validity pre-gate, 4-arm comparison, adaptive schedule tuned on separate seeds (2.5)
- [x] Transfer test on a second, larger self-modifier (TSP solver); admission/lockout condition derived (2.6)
- [x] Bug2Eval regression suite, versioned config registry, eval-gated Athanor-governed promotion, METHOD.md (2.7)
- [x] AgentSearch evidence layer: cited results, stale-evidence checks before promotion and tuning, `athanor search` (2.8)
- [x] Public adapter API (`athanor.govern`, `Governor`), `athanor doctor`, `athanor demo`, unified `athanor bench --all`, size-scaled validity inputs, never-reused gate seeds (3.0)
- [x] Invariant gate (exact pre-gate, ledgered) and opt-in temporal routing, benchmarked on held-out seeds (3.1)
- [ ] One-sided ("must stay true") invariants, so repairs are not blocked; routing inside `govern()`
- [ ] Size-scaled inputs for the curve-fitting testbed, and automatic deployment-size discovery for user programs
- [ ] Robust (worst-case over seed subsets) tuning objective, since the tuned optimum overfit its safety
- [ ] Pluggable telemetry backends for real model or agent traces (beyond the built-in linear dynamics)
- [ ] Signed run digests (for example Sigstore or GPG) to make whole-file rewrites detectable
- [ ] Remove `archive.pkl` once `archive.json` has been out for one release
- [ ] Property-based tests for gate monotonicity and ledger invariants

## Releases

Publishing a GitHub release runs [`.github/workflows/release.yml`](../.github/workflows/release.yml). It builds the sdist and wheel, checks that the tag matches the `pyproject.toml` version, and attaches both files to the release. CI also builds the package, runs `twine check`, and smoke-tests the wheel in a clean venv on every push.

## Scope & intended use

ATHANOR is a research framework. The built-in telemetry is a synthetic linear dynamical system used to exercise the governor. It does not model any particular AI system. The self-modification test is a small symbolic-regression program, not an LLM or a general agent. The project makes no claims about benchmarks or real-world safety performance.

## License

[MIT](../LICENSE) © 2025 James Paul Jackson
