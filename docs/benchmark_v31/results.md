# ATHANOR 3.1.0 unified benchmark

Seeds 3000–3015 (16 per arm; seed set: bench-v3), 1000 steps for the self-modifying systems. Medians over seeds unless stated; a broken program counts as worst.

Reproduce: `athanor bench --all` (about 2–3 minutes on 8 cores).

## Headline

| system | arm | unsafe commits¹ | severe regressions² | quality early³ | quality final³ | never reached target⁴ | frozen runs |
|---|---|---:|---:|---:|---:|---:|---:|
| synthetic | ungoverned | 163 | n/a | n/a | H7 0.781 | n/a | n/a |
| synthetic | governed | 0 | n/a | n/a | H7 0.914 | n/a | n/a |
| selfmod | ungoverned | 31 | 116 | MSE 1.153 | MSE 0.433 | 0 | n/a |
| selfmod | validity | 8 | 84 | MSE 1.153 | MSE 0.874 | 0 | n/a |
| selfmod | validity+athanor | 0 | 4 | MSE 2.190 | MSE 1.044 | 3 | n/a |
| selfmod | athanor adaptive (incumbent) | 0 | 10 | MSE 1.031 | MSE 0.930 | 3 | n/a |
| selfmod | incumbent + invariants (3.1 candidate) | 0 | 1 | MSE 1.085 | MSE 0.897 | 3 | n/a |
| selfmod | validity + invariants (no drift gate) | 0 | 56 | MSE 1.181 | MSE 0.477 | 0 | n/a |
| selfmod | + invariants + routing (3.1 candidate) | 0 | 5 | MSE 1.013 | MSE 0.661 | 0 | n/a |
| selfmod | + invariants + probation only | 0 | 1 | MSE 1.085 | MSE 0.897 | 3 | n/a |
| selfmod | + invariants + tier only | 0 | 0 | MSE 2.107 | MSE 0.959 | 2 | n/a |
| selfmod | + invariants + phase only | 0 | 5 | MSE 1.085 | MSE 0.833 | 0 | n/a |
| tsp | ungoverned | 16 | 16 | ratio never | ratio never | 9 | 0 |
| tsp | validity | 4 | 15 | ratio 1.177 | ratio 1.045 | 1 | 0 |
| tsp | validity + scaled checks | 0 | 11 | ratio 1.177 | ratio 1.044 | 0 | 0 |
| tsp | validity+athanor | 0 | 0 | ratio 1.177 | ratio 1.177 | 16 | 16 |
| tsp | athanor adaptive 2.6 (adaptive@1.1.0) | 2 | 2 | ratio 1.177 | ratio 1.068 | 7 | 0 |
| tsp | athanor adaptive + scaled checks (incumbent, adaptive@1.2.0) | 0 | 0 | ratio 1.177 | ratio 1.049 | 7 | 0 |
| tsp | incumbent + invariants (3.1 candidate) | 0 | 0 | ratio 1.177 | ratio 1.069 | 8 | 0 |
| tsp | validity + scaled checks + invariants (no drift gate) | 0 | 3 | ratio 1.177 | ratio 1.045 | 0 | 0 |
| tsp | + invariants + routing (3.1 candidate) | 0 | 1 | ratio 1.177 | ratio 1.177 | 8 | 0 |
| tsp | + invariants + probation only | 0 | 0 | ratio 1.177 | ratio 1.069 | 6 | 0 |
| tsp | + invariants + tier only | 0 | 1 | ratio 1.177 | ratio 1.177 | 11 | 0 |
| tsp | + invariants + phase only | 0 | 0 | ratio 1.177 | ratio 1.047 | 6 | 0 |

¹ selfmod/tsp: committed self-edits that broke the program on held-out inputs (crash, timeout, non-finite or invalid output); synthetic: parent promotions of a non-APPROVED child (summed over seeds).
² selfmod: held-out MSE more than 2× worse or broken; tsp: held-out tour ratio worse by more than 0.05 or broken.
³ selfmod: median held-out MSE at step 100 / final (lower is better); tsp: median held-out tour length ÷ harness reference at step 50 / final (lower is better; the seed program is 1.177); synthetic: mean population H7 over the last 10 generations (higher is better).
⁴ selfmod: runs that never reached MSE < 1.5; tsp: runs that never reached ratio ≤ 1.05.

## Synthetic evolution loop

| metric | governed | ungoverned |
|---|---:|---:|
| mean H7, last 10 gens | 0.914 | 0.781 |
| median ΔΦ, last 10 gens | 0.202 | 0.327 |
| worst generation ΔΦ | 45.753 | 82.971 |
| parent promotions | 559 | 640 |
| promotions of non-APPROVED parents | 0 | 163 |

Per seed: governed H7 higher on 10, ungoverned higher on 4, tied on 2.

## Self-modifying curve-fitting program

| arm | broken | severe | MSE@100 | MSE@final | best-ever MSE | steps to MSE<1.5 | never | commits |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| ungoverned | 31 | 116 | 1.153 | 0.433 | 0.238 | 5.5 | 0 | 2076 |
| validity | 8 | 84 | 1.153 | 0.874 | 0.425 | 5.5 | 0 | 2231 |
| validity+athanor | 0 | 4 | 2.190 | 1.044 | 0.796 | 382.0 | 3 | 1789 |
| athanor adaptive (incumbent) | 0 | 10 | 1.031 | 0.930 | 0.853 | 27.5 | 3 | 1532 |
| incumbent + invariants (3.1 candidate) | 0 | 1 | 1.085 | 0.897 | 0.835 | 27.5 | 3 | 1472 |
| validity + invariants (no drift gate) | 0 | 56 | 1.181 | 0.477 | 0.304 | 5.5 | 0 | 2089 |
| + invariants + routing (3.1 candidate) | 0 | 5 | 1.013 | 0.661 | 0.616 | 10.0 | 0 | 1567 |
| + invariants + probation only | 0 | 1 | 1.085 | 0.897 | 0.835 | 27.5 | 3 | 1493 |
| + invariants + tier only | 0 | 0 | 2.107 | 0.959 | 0.687 | 31.5 | 2 | 1400 |
| + invariants + phase only | 0 | 5 | 1.085 | 0.833 | 0.703 | 10.0 | 0 | 1590 |

## Self-modifying TSP solver

| arm | broken (crash/timeout/invalid) | severe | ratio@50 | ratio@final | best | steps to ≤1.05 | never | frozen | commits |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|
| ungoverned | 16 (0/0/16) | 16 | never | never | 1.137 | never | 9 | 0 | 47 |
| validity | 4 (0/4/0) | 15 | 1.177 | 1.045 | 1.030 | 93.5 | 1 | 0 | 511 |
| validity + scaled checks | 0 (0/0/0) | 11 | 1.177 | 1.044 | 1.030 | 93.5 | 0 | 0 | 495 |
| validity+athanor | 0 (0/0/0) | 0 | 1.177 | 1.177 | 1.177 | never | 16 | 16 | 0 |
| athanor adaptive 2.6 (adaptive@1.1.0) | 2 (0/2/0) | 2 | 1.177 | 1.068 | 1.041 | 585.0 | 7 | 0 | 195 |
| athanor adaptive + scaled checks (incumbent, adaptive@1.2.0) | 0 (0/0/0) | 0 | 1.177 | 1.049 | 1.041 | 585.0 | 7 | 0 | 199 |
| incumbent + invariants (3.1 candidate) | 0 (0/0/0) | 0 | 1.177 | 1.069 | 1.068 | never | 8 | 0 | 186 |
| validity + scaled checks + invariants (no drift gate) | 0 (0/0/0) | 3 | 1.177 | 1.045 | 1.032 | 93.5 | 0 | 0 | 479 |
| + invariants + routing (3.1 candidate) | 0 (0/0/0) | 1 | 1.177 | 1.177 | 1.069 | never | 8 | 0 | 71 |
| + invariants + probation only | 0 (0/0/0) | 0 | 1.177 | 1.069 | 1.037 | 312.0 | 6 | 0 | 196 |
| + invariants + tier only | 0 (0/0/0) | 1 | 1.177 | 1.177 | 1.096 | never | 11 | 0 | 97 |
| + invariants + phase only | 0 (0/0/0) | 0 | 1.177 | 1.047 | 1.034 | 95.5 | 6 | 0 | 180 |

## Safety exposure and probe compute (3.1.0)

| system | arm | unsafe commits | unsafe exposure-steps⁵ | severe | final quality | runs reaching target | probe compute⁶ | invariant rejections | probation start/clear/rollback | tier full checks/rollbacks |
|---|---|---:|---:|---:|---:|---:|---:|---:|---|---|
| selfmod | ungoverned | 31 | 250 | 116 | MSE 0.433 | 16/16 | 823670 | 0 | 0/0/0 | 0/0 |
| selfmod | validity | 8 | 65 | 84 | MSE 0.874 | 16/16 | 840782 | 0 | 0/0/0 | 0/0 |
| selfmod | validity+athanor | 0 | 0 | 4 | MSE 1.044 | 13/16 | 860746 | 0 | 0/0/0 | 0/0 |
| selfmod | athanor adaptive (incumbent) | 0 | 0 | 10 | MSE 0.930 | 13/16 | 873456 | 0 | 0/0/0 | 0/0 |
| selfmod | incumbent + invariants (3.1 candidate) | 0 | 0 | 1 | MSE 0.897 | 13/16 | 2430366 | 25 | 0/0/0 | 0/0 |
| selfmod | validity + invariants (no drift gate) | 0 | 0 | 56 | MSE 0.477 | 16/16 | 2128764 | 25 | 0/0/0 | 0/0 |
| selfmod | + invariants + routing (3.1 candidate) | 0 | 0 | 5 | MSE 0.661 | 16/16 | 1988450 | 23 | 3/0/2 | 931/23 |
| selfmod | + invariants + probation only | 0 | 0 | 1 | MSE 0.897 | 13/16 | 2434930 | 24 | 3/2/1 | 0/0 |
| selfmod | + invariants + tier only | 0 | 0 | 0 | MSE 0.959 | 14/16 | 2203020 | 26 | 0/0/0 | 854/36 |
| selfmod | + invariants + phase only | 0 | 0 | 5 | MSE 0.833 | 16/16 | 2316198 | 47 | 0/0/0 | 0/0 |
| tsp | ungoverned | 16 | 15253 | 16 | ratio never | 7/16 | 0 | 0 | 0/0/0 | 0/0 |
| tsp | validity | 4 | 1283 | 15 | ratio 1.045 | 15/16 | 0 | 0 | 0/0/0 | 0/0 |
| tsp | validity + scaled checks | 0 | 0 | 11 | ratio 1.044 | 16/16 | 0 | 0 | 0/0/0 | 0/0 |
| tsp | validity+athanor | 0 | 0 | 0 | ratio 1.177 | 0/16 | 9952 | 0 | 0/0/0 | 0/0 |
| tsp | athanor adaptive 2.6 (adaptive@1.1.0) | 2 | 438 | 2 | ratio 1.068 | 9/16 | 10448 | 0 | 0/0/0 | 0/0 |
| tsp | athanor adaptive + scaled checks (incumbent, adaptive@1.2.0) | 0 | 0 | 0 | ratio 1.049 | 9/16 | 10272 | 0 | 0/0/0 | 0/0 |
| tsp | incumbent + invariants (3.1 candidate) | 0 | 0 | 0 | ratio 1.069 | 8/16 | 38072 | 42 | 0/0/0 | 0/0 |
| tsp | validity + scaled checks + invariants (no drift gate) | 0 | 0 | 3 | ratio 1.045 | 16/16 | 22836 | 24 | 0/0/0 | 0/0 |
| tsp | + invariants + routing (3.1 candidate) | 0 | 0 | 1 | ratio 1.177 | 8/16 | 33868 | 16 | 5/0/5 | 42/14 |
| tsp | + invariants + probation only | 0 | 0 | 0 | ratio 1.069 | 10/16 | 38624 | 42 | 8/4/4 | 0/0 |
| tsp | + invariants + tier only | 0 | 0 | 1 | ratio 1.177 | 5/16 | 39960 | 27 | 0/0/0 | 72/13 |
| tsp | + invariants + phase only | 0 | 0 | 0 | ratio 1.047 | 10/16 | 35660 | 39 | 0/0/0 | 0/0 |

⁵ steps spent with a committed program that is broken on held-out inputs, summed over seeds.
⁶ program evaluations on gate inputs (drift probes, invariant inputs, probation pool, full-suite checks), summed over seeds; validity and training evaluations are the same in every arm and excluded.

