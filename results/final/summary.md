# Final analysis (from saved artifacts)

Repeats: r1, r2, r3, r4. Tasks: 23. Runs: 288.

## Table 1. Strict mean F1 per repeat (valid runs only) and validity

| Condition | r1 F1 (valid/total) | r2 F1 (valid/total) | r3 F1 (valid/total) | r4 F1 (valid/total) | Mean of repeats | SD of repeats |
|---|---|---|---|---|---|---|
| C0 | 0.146 (8/13) | 0.146 (8/13) | 0.141 (14/23) | 0.141 (14/23) | 0.144 | 0.003 |
| C1 | 0.123 (12/13) | 0.105 (11/13) | 0.105 (19/23) | 0.105 (19/23) | 0.109 | 0.009 |
| C2 | 0.094 (12/13) | 0.082 (12/13) | 0.099 (20/23) | 0.099 (20/23) | 0.093 | 0.008 |
| C3 | 0.062 (10/13) | 0.079 (10/13) | 0.053 (16/23) | 0.053 (16/23) | 0.062 | 0.012 |

## Table 2. Task-level F1 (repeats averaged within task)

Strict: tasks with at least one valid run, valid runs only. All-tasks: every task, rejected runs scored 0.

| Condition | Strict tasks | Strict mean F1 ± SD | All tasks | All-tasks mean F1 ± SD |
|---|---|---|---|---|
| C0 | 14 | 0.141 ± 0.121 | 23 | 0.086 ± 0.117 |
| C1 | 20 | 0.106 ± 0.090 | 23 | 0.087 ± 0.090 |
| C2 | 20 | 0.092 ± 0.111 | 23 | 0.080 ± 0.108 |
| C3 | 16 | 0.055 ± 0.082 | 23 | 0.039 ± 0.073 |

## Table 3. Paired comparison against C0 (all tasks, rejected = 0)

Wilcoxon signed-rank (two-sided, zero differences dropped); dz = mean difference / SD of differences; 95% CI by bootstrap (10,000 resamples, seed 42). Exploratory, no multiplicity correction.

| Comparison | n | Mean ΔF1 | 95% CI | dz | p | better/tie/worse |
|---|---|---|---|---|---|---|
| C1 vs C0 | 23 | +0.001 | [-0.059, +0.057] | 0.00 | 0.733 | 8 / 8 / 7 |
| C2 vs C0 | 23 | -0.006 | [-0.067, +0.054] | -0.04 | 0.977 | 8 / 8 / 7 |
| C3 vs C0 | 23 | -0.047 | [-0.101, +0.004] | -0.36 | 0.149 | 5 / 9 / 9 |

Friedman test across C0-C3 on 23 tasks: chi2 = 3.84, p = 0.280.


Tasks valid in all four conditions in every repeat: 3 (ripple-ant-ivy-IVY-1141, ripple-ant-ivy-IVY-1423, ripple-ant-ivy-IVY-1531).

| Condition | Mean F1 on paired tasks |
|---|---|
| C0 | 0.093 |
| C1 | 0.042 |
| C2 | 0.000 |
| C3 | 0.000 |

## Table 4. Cost per run (mean over all runs, repeats pooled)

| Condition | Input tokens | Output tokens | Latency (s) | Input ratio to C0 |
|---|---|---|---|---|
| C0 | 1,744 | 542 | 15.3 | 1.0x |
| C1 | 8,787 | 609 | 20.6 | 5.0x |
| C2 | 11,119 | 600 | 18.4 | 6.4x |
| C3 | 13,452 | 602 | 19.8 | 7.7x |

## Table 5. Model-free baselines (from each task's first available artifact)

| Baseline | Tasks | Mean F1 ± SD |
|---|---|---|
| dependency | 23 | 0.031 ± 0.091 |
| historical_cochange | 23 | 0.151 ± 0.125 |

## Table 6. Run-to-run variation (same prompts, model and settings)

| Cond. | Pairs | Identical | Top-10 Jaccard | Same status | Mean abs ΔF1 | Max abs ΔF1 |
|---|---|---|---|---|---|---|
| C0 | 88 | 53 | 0.852 | 88/88 | 0.000 | 0.000 |
| C1 | 88 | 59 | 0.877 | 85/88 | 0.007 | 0.167 |
| C2 | 88 | 46 | 0.771 | 88/88 | 0.017 | 0.182 |
| C3 | 88 | 65 | 0.917 | 88/88 | 0.008 | 0.167 |

All conditions: 223/352 identical ranked lists; mean abs ΔF1 0.009, max 0.182 over 274 pairs valid in both.

Mean within-cell SD of F1 over repeats (cells valid in every repeat, n = 41): 0.009.

## Table 7. Rejected runs (all repeats)

| Condition | Rejected / total | Missing at parent | Duplicate path | Other |
|---|---|---|---|---|
| C0 | 28 / 72 | 22 | 6 | 0 |
| C1 | 11 / 72 | 11 | 0 | 0 |
| C2 | 8 / 72 | 4 | 4 | 0 |
| C3 | 20 / 72 | 14 | 6 | 0 |

## Table 8. Gold paths by category: offered in candidate list, and hit in top-10 (valid runs, repeats pooled)

| Kind of path | Gold | Offered | Hit (any) | Hit (C0) | Hit (C3) |
|---|---|---|---|---|---|
| production Java | 49 | 40 | 22 | 13 | 7 |
| test file | 14 | 6 | 1 | 1 | 0 |
| change log | 18 | 17 | 0 | 0 | 0 |
| other non-Java | 13 | 0 | 0 | 0 | 0 |

Total gold paths 94; offered 63 (0.670); hit by any run 23 (0.245); hit among offered 23/63.

## Table 9. All-tasks F1 by repository (repeats averaged within task; rejected = 0)

| Repository | Tasks | C0 | C1 | C2 | C3 |
|---|---|---|---|---|---|
| Ivy | 14 | 0.087 ± 0.103 | 0.058 ± 0.078 | 0.064 ± 0.103 | 0.030 ± 0.070 |
| Compress | 9 | 0.084 ± 0.142 | 0.132 ± 0.093 | 0.104 ± 0.116 | 0.052 ± 0.079 |

## Table 10. Per-task F1 (valid repeats averaged; k/n = valid repeats if some were rejected; rej. = all rejected)

| Task | Gold | C0 | C1 | C2 | C3 |
|---|---|---|---|---|---|
| IVY-1028 | 2 | 0.17 | 0.17 (1/4) | 0.17 | 0.00 |
| IVY-1096 | 8 | 0.00 | 0.00 | 0.00 | 0.00 |
| IVY-112 | 7 | 0.12 | 0.12 | 0.00 | rej. |
| IVY-1141 | 3 | 0.00 | 0.00 | 0.00 | 0.00 |
| IVY-123 | 3 | rej. | rej. | rej. | rej. |
| IVY-1423 | 6 | 0.12 | 0.12 | 0.00 | 0.00 |
| IVY-1475 | 3 | 0.15 | rej. | 0.12 | 0.16 |
| IVY-1522 | 2 | rej. | 0.12 | 0.00 | 0.04 |
| IVY-1531 | 3 | 0.15 | 0.00 | 0.00 | 0.00 |
| IVY-237 | 2 | rej. | 0.00 | 0.09 | 0.00 |
| IVY-248 | 2 | 0.17 | 0.17 | 0.18 | rej. |
| IVY-355 | 4 | 0.00 | 0.00 | 0.00 | 0.00 |
| IVY-681 | 8 | 0.33 | 0.22 | 0.33 | 0.22 |
| IVY-885 | 2 | 0.00 | 0.00 | 0.00 | 0.00 |
| COMPRESS-119 | 3 | rej. | 0.31 | 0.33 | 0.17 |
| COMPRESS-160 | 3 | rej. | 0.15 | 0.17 | rej. |
| COMPRESS-236 | 6 | rej. | 0.13 | 0.13 | rej. |
| COMPRESS-253 | 3 | rej. | 0.17 | 0.00 | 0.00 |
| COMPRESS-276 | 8 | rej. | 0.11 | 0.12 | 0.12 |
| COMPRESS-286 | 8 | 0.11 | rej. | rej. | rej. |
| COMPRESS-289 | 2 | 0.36 | 0.00 | 0.00 | 0.00 |
| COMPRESS-469 | 4 | 0.29 | 0.15 | rej. | rej. |
| COMPRESS-74 | 2 | rej. | 0.17 | 0.18 | 0.18 |

## Table 11. Tasks: changed paths, Java files, change-log label, candidate coverage

| Task | Paths | Java | Change log | Offered |
|---|---|---|---|---|
| IVY-1028 | 2 | 1 | yes | 2/2 |
| IVY-1096 | 8 | 4 | yes | 4/8 |
| IVY-112 | 7 | 4 | yes | 5/7 |
| IVY-1141 | 3 | 2 | yes | 0/3 |
| IVY-123 | 3 | 2 | yes | 3/3 |
| IVY-1423 | 6 | 2 | yes | 3/6 |
| IVY-1475 | 3 | 2 | no | 1/3 |
| IVY-1522 | 2 | 2 | no | 1/2 |
| IVY-1531 | 3 | 2 | no | 2/3 |
| IVY-237 | 2 | 1 | yes | 2/2 |
| IVY-248 | 2 | 1 | yes | 2/2 |
| IVY-355 | 4 | 4 | no | 3/4 |
| IVY-681 | 8 | 4 | yes | 5/8 |
| IVY-885 | 2 | 1 | yes | 1/2 |
| COMPRESS-119 | 3 | 2 | yes | 3/3 |
| COMPRESS-160 | 3 | 2 | yes | 2/3 |
| COMPRESS-236 | 6 | 4 | yes | 3/6 |
| COMPRESS-253 | 3 | 2 | yes | 2/3 |
| COMPRESS-276 | 8 | 7 | yes | 8/8 |
| COMPRESS-286 | 8 | 7 | yes | 4/8 |
| COMPRESS-289 | 2 | 2 | no | 2/2 |
| COMPRESS-469 | 4 | 3 | yes | 3/4 |
| COMPRESS-74 | 2 | 1 | yes | 2/2 |

## Table 12. Seed anchoring on tasks whose seed file is NOT a changed file

The seed file is the top lexical match to the issue; C1-C3 show its source. It is a changed file in 3 of 23 tasks. Rates use every run, including rejected ones (raw paths).

| Condition | Runs | Seed at rank 1 | Seed in top 3 |
|---|---|---|---|
| C0 | 64 | 0 (0%) | 18 (28%) |
| C1 | 64 | 18 (28%) | 34 (53%) |
| C2 | 64 | 36 (56%) | 42 (66%) |
| C3 | 64 | 14 (22%) | 28 (44%) |

## Table 13. Strict-all-tasks versus lenient scoring (task-level F1, repeats averaged)

Lenient: a rejected run is scored on its valid, first-occurrence paths only (no new model calls); a rejected run without usable paths scores 0.

| Condition | Strict (rejected = 0) | Lenient | Mean paths dropped in rejected runs |
|---|---|---|---|
| C0 | 0.086 | 0.174 | 1.8 |
| C1 | 0.087 | 0.119 | 1.1 |
| C2 | 0.080 | 0.097 | 2.5 |
| C3 | 0.039 | 0.068 | 2.0 |

## Table 14. Mean reciprocal rank of the first changed file (valid runs) and F1 by number of changed paths

| Condition | Valid runs | MRR (valid) | MRR (all runs, lenient) | No hit (valid) | F1: 2 paths | F1: 3-5 paths | F1: 6-12 paths |
|---|---|---|---|---|---|---|---|
| C0 | 44 | 0.675 | 0.774 | 10 | 0.100 (n=7) | 0.066 (n=9) | 0.098 (n=7) |
| C1 | 61 | 0.394 | 0.408 | 21 | 0.071 (n=7) | 0.086 (n=9) | 0.102 (n=7) |
| C2 | 64 | 0.267 | 0.293 | 33 | 0.089 (n=7) | 0.069 (n=9) | 0.083 (n=7) |
| C3 | 52 | 0.252 | 0.321 | 33 | 0.032 (n=7) | 0.036 (n=9) | 0.049 (n=7) |

## Table 15. Task-level MRR (lenient, all runs) against C0 (exploratory, added after seeing the F1 results)

| Comparison | n | Mean ΔMRR | 95% CI | dz | p | better/tie/worse |
|---|---|---|---|---|---|---|
| C1 vs C0 | 23 | -0.343 | [-0.506, -0.190] | -0.87 | 0.001 | 1/11/11 |
| C2 vs C0 | 23 | -0.441 | [-0.615, -0.275] | -1.04 | 0.001 | 0/9/14 |
| C3 vs C0 | 23 | -0.430 | [-0.609, -0.258] | -0.98 | 0.000 | 0/10/13 |

## Table 16. Environment and model digest over all runs

| Ollama | Python | Platform | Runs |
|---|---|---|---|
| 0.40.22 | 3.11.9 | Windows-10-10.0.26200-SP0 | 184 |
| 0.40.17 | 3.11.9 | Windows-10-10.0.26200-SP0 | 52 |
| 0.40.15 | 3.11.9 | Windows-10-10.0.26200-SP0 | 48 |
| 0.40.14 | 3.11.9 | Windows-10-10.0.26200-SP0 | 4 |

Model digests: dae161e27b0e (288 runs)

Prompt hash identical across all repeats in 92 of 92 cells.

## Table 17. Repeat pairs: same Ollama version or not

| Pair | Ollama versions (first / second) | Cells | Identical lists | Mean abs ΔF1 |
|---|---|---|---|---|
| r1 vs r2 | 0.40.14/0.40.15 vs 0.40.17 | 52 | 29 | 0.013 |
| r1 vs r3 | 0.40.14/0.40.15 vs 0.40.22 | 52 | 26 | 0.005 |
| r1 vs r4 | 0.40.14/0.40.15 vs 0.40.22 | 52 | 27 | 0.005 |
| r2 vs r3 | 0.40.17 vs 0.40.22 | 52 | 28 | 0.017 |
| r2 vs r4 | 0.40.17 vs 0.40.22 | 52 | 26 | 0.018 |
| r3 vs r4 | 0.40.22 vs 0.40.22 | 92 | 87 | 0.000 |

Same-version pairs: 87/92 identical lists. Mixed-version pairs: 136/260.

