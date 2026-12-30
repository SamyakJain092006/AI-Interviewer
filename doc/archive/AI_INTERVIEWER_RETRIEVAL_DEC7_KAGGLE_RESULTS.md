# December 7 Kaggle retrieval results

All nine archives produced the expected benchmark outputs. The measurements below come from the saved Kaggle T4 runs. I recomputed the counts, medians and nearest-rank p95s locally from the archived rows where available. The BM25 runs used the CPU in those Kaggle sessions.

## B vs C2 confirmation

| Arm | Groups in pool | Groups packed | Complete | Cross-file complete | Cold median / p95 / max (s) | Runs | Timing gate |
| --- | --- | --- | --- | --- | --- | --- | --- |
| B | 35/37 | 24/37 | 19/32 | 1/5 | 74.58 / 75.38 / 75.41 | 20/20 | PASS |
| C2 | 36/37 | 24/37 | 19/32 | 3/5 | 72.98 / 73.46 / 73.65 | 20/20 | PASS |

Cold times use the confirmation contract's retrieval-start field plus the 10-second reserve. Charging the full process lifetime plus that reserve also passes for both arms. Peak RSS and allocated VRAM were 1,730.61 and 319.08 MiB for B, and 1,664.42 and 221.57 MiB for C2. Quality replays and all 20 packed timing digests matched within each arm. There were zero wrong-repository hits.

C2 gained completions on `E-SC-02`, `E-TR-04` and `E-EK-04` and lost them on `E-TR-06`, `E-TT-02` and `E-PS-04`. The other 26 answerable cases tied. C2 packed 8/10 cross-file groups against B's 6/10. The confirmation contract keeps B as the general reference and identifies C2 for workloads where cross-file completion matters. Both fell short of 97% packed recall. [Confirmation contract](../../runs/retrieval-experiment/worktree/doc/AI_INTERVIEWER_RETRIEVAL_KAGGLE_RESULTS.md)

## A vs C2 vs C5 on synthetic repositories

| Budget (bytes) | Arm | Groups in pool | Groups packed | Complete | Cross-file complete | Query median / p95 / max (ms, n=246) |
| --- | --- | --- | --- | --- | --- | --- |
| 8,192 | A | 60/74 | 60/74 | 52/66 | 4/8 | 0.146 / 1.159 / 1.342 |
| 8,192 | C2 | 74/74 | 60/74 | 52/66 | 4/8 | 29.589 / 32.027 / 43.375 |
| 8,192 | C5 | 74/74 | 60/74 | 52/66 | 4/8 | 26.789 / 30.364 / 43.244 |
| 4,096 | A | 60/74 | 60/74 | 52/66 | 4/8 | 0.144 / 1.136 / 1.250 |
| 4,096 | C2 | 74/74 | 60/74 | 52/66 | 4/8 | 29.789 / 32.500 / 53.379 |
| 4,096 | C5 | 74/74 | 60/74 | 52/66 | 4/8 | 26.574 / 28.056 / 41.534 |
| 2,048 | A | 60/74 | 60/74 | 52/66 | 4/8 | 0.151 / 1.170 / 1.421 |
| 2,048 | C2 | 74/74 | 60/74 | 52/66 | 4/8 | 29.395 / 31.957 / 46.357 |
| 2,048 | C5 | 74/74 | 60/74 | 52/66 | 4/8 | 26.451 / 28.950 / 43.320 |

| Arm | 64 KiB median / p95 / max (s, n=3) | 1 MiB (s, n=3) | 6 MiB (s, n=20) | 6 MiB peak RSS / CUDA allocated (MiB) |
| --- | --- | --- | --- | --- |
| A | 10.27 / 10.30 / 10.30 | 10.49 / 10.50 / 10.50 | 11.54 / 11.64 / 11.64 | 105.43 / 0 |
| C2 | 20.87 / 20.95 / 20.95 | 26.95 / 26.96 / 26.96 | 50.88 / 51.17 / 51.25 | 1,616.05 / 221.54 |
| C5 | 20.60 / 20.65 / 20.65 | 26.07 / 26.08 / 26.08 | 47.45 / 47.86 / 47.93 | 1,602.85 / 173.54 |

Timing uses the full worker subprocess wall time plus the 10-second reserve. All 78 processes succeeded and each arm passed the 120 s p95 and 240 s maximum gates. At 6 MiB the median CPU core-seconds were 1.89, 40.80 and 37.29 for A, C2 and C5. The smaller smoke ran 1/1 cold process per arm and each arm packed 4/4 groups.

Across all budgets each arm packed 12/16 cross-file groups and returned context for all 16 unsupported queries, totaling 12,350 bytes per arm. Maximum packed context was 1,490 bytes and there were zero wrong-repository hits. Both 8,192-byte quality replays matched within each arm. There were no paired packed-group count gains or losses against A. The hybrids found 14 extra groups in the pool, all of which were lost in packing. The score of 60/74 (81.1%) does not meet the release target. A is the simplest supported choice on this synthetic workload. [Comparison contract](../../runs/retrieval-experiment/worktree/doc/AI_INTERVIEWER_RETRIEVAL_AC2C5_BENCHMARK.md)

## C5 top-two packing on starter-kit transfer questions

| Arm | Groups in pool | Groups packed | Complete | Cross-file complete | Irrelevant bytes | Unsupported bytes | Cold median / p95 / max (s) | Peak RSS / CUDA allocated (MiB) | Median CPU core-s |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| BM25 | 27/30 | 16/30 | 12/24 | 1/6 | 267,724 | 98,006 | 11.59 / 11.69 / 11.71 | 105.45 / 0 | 1.93 |
| C5 current | 30/30 | 22/30 | 17/24 | 4/6 | 262,025 | 98,019 | 49.41 / 50.16 / 50.30 | 1,602.84 / 173.54 | 39.15 |
| C5 top-two | 30/30 | 22/30 | 17/24 | 4/6 | 262,025 | 98,019 | 48.91 / 49.74 / 49.87 | 1,602.93 / 173.54 | 38.68 |

Smoke completed 1/1 cold process and packed 1/4 groups per arm. Both quality replays matched within each arm and both C5 arms had identical ranking scores. All 12 unsupported questions returned context in each arm. No wrong-repository hits were recorded, and no row exceeded 8,192 bytes.

Top-two gained zero groups and lost zero against current C5, so it failed the predeclared condition for proceeding to timing. The archived timing job nevertheless exists. All three arms completed 20/20 processes within the cold limits on the 6 MiB workload, including the reserve. Against BM25, both C5 packers gained six groups across five cases and lost none. They reached 22/30 (73.3%), below 97%. Keep the current C5 packer for further comparison. The integrated run is still needed for any C5 promotion decision. [Packing contract](../../runs/retrieval-experiment/worktree/doc/AI_INTERVIEWER_RETRIEVAL_PACKING_TRIAL.md)

## Similarity metric inside C5

| Metric | Synthetic dense order / packed changes (of 82) | Transfer dense order / packed changes (of 36) | Transfer irrelevant / unsupported bytes | 6 MiB score-and-sort median / p95 / max (ms, n=1,728) |
| --- | --- | --- | --- | --- |
| Cosine | 0 / 0 | 0 / 0 | 262,025 / 98,019 | 0.2347 / 0.3661 / 1.5222 |
| Raw dot | 48 / 0 | 36 / 1 | 261,940 / 98,019 | 0.2441 / 0.3702 / 1.5203 |
| Manhattan | 79 / 0 | 36 / 7 | 261,907 / 97,996 | 0.3573 / 0.5150 / 2.7272 |

Smoke and both quality datasets passed the cosine reference and unit-Euclidean controls. Each metric captured 74/74 synthetic groups and 30/30 transfer groups in both the dense top 50 and the reranked pool. All packed 60/74 and 22/30 respectively, completing 52/66 and 17/24 answerable queries and 4/8 and 4/6 cross-file queries. Each alternative recorded zero wins and zero losses on both datasets, with 66 synthetic ties and 24 transfer ties. Raw dot changed dense order on 84/118 cases, evidence that vector magnitude affected rank. The archive omits per-vector norms, so their distribution could not be checked.

The quality archive retains raw dense timing samples. The synthetic median/p95 was 0.011/0.042 ms (cosine), 0.012/0.040 ms (raw dot), and 0.021/0.071 ms (Manhattan), using 738 trials per metric. The transfer median/p95 was 0.051/0.105, 0.053/0.102, and 0.075/0.158 ms respectively, using 324 trials per metric. The separate scale archive retained only aggregate statistics, reported above as archived. It measures ranking on precomputed vectors. Keep cosine under the predeclared rule because neither alternative added packed evidence. [Metrics contract](../../runs/retrieval-experiment/worktree/doc/AI_INTERVIEWER_EMBEDDING_METRICS_BENCHMARK.md)

## Evidence

All nine archives were read as data. Their recorded package hashes matched the corresponding local upload archives. The unpacked input and the local rescore output contain the smoke, quality, timing and resource rows used above. The score-and-sort scale aggregates are the exception described in the metrics section. [Extracted archives](../../runs/retrieval-kaggle-dec7) · [Local rescore output](../../runs/m1-autopilot-20261221T071028Z/dec7-rescore.txt) · [Rescore script](../../runs/m1-autopilot-20261221T071028Z/rescore_dec7.py)
