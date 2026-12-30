# Phase 2 Kaggle evaluator notebook draft, 2026-12-25

The [notebook](../../runs/phase2-20261225-OVEgRy/notebook.ipynb) is a local draft with [private, GPU-enabled, Internet Off metadata](../../runs/phase2-20261225-OVEgRy/kernel-metadata.json). It stages the main account's code dataset v1 and runtime/model fetch outputs v1 using the prior Granite setup. The original code manifest is `a2ccd841401583494d446d4d05d1ab1660a266f32e9182bc2a5d7f4097249b32`. The full current adapter overlay [manifest](../../runs/phase2-20261225-OVEgRy/adapter-manifest.json) is `144778d58942bb05411b0af76fd888f5e150191c78495fbc2ca6ca7819314e09`. The notebook checks the base manifest, each overlay file and the two artifact part manifests. Runtime installation uses the prior M1 pinned wheel path and recorded offline source fallback.

The design question was how to use the current adapter with the measured artifacts and preserve the evaluator entry point. The baseline is the existing private ClaimWorker notebook with a fixed benchmark and a file overlay. A new versioned code dataset would simplify assembly. This draft reuses the measured v1 inputs with a complete, verified adapter overlay because the code manifest can be checked locally and the Kaggle API is unavailable here. An actual mount, wheel or import failure on the T4 would warrant revisiting that choice.

The final cell invokes a child with the pinned interpreter when setup succeeds. The child calls `run(adapter)` with the original harness parameters from the environment, and prints `model_error` before running on rules if setup or model load fails. Harness output contains method latency. The notebook records separate load time and samples process-tree RSS and GPU device 0 used memory every 250 ms plus the sampling call duration. T4 readings require a live Kaggle run.

| Check | Result |
| --- | --- |
| Missing model inputs, candidate 02 AI-only, two fresh processes | Both exit 0. Eleven serialized method/reply pairs identical. Both emitted `model_error`. [Run A](../../runs/phase2-20261225-OVEgRy/fallback-02-a.log), [run B](../../runs/phase2-20261225-OVEgRy/fallback-02-b.log) |
| Missing model inputs, candidate 01 AI-only | Exit 0. Public sample reached a valid zero-turn report. [Run](../../runs/phase2-20261225-OVEgRy/fallback-01.log) |
| Ranking via `HARNESS_RANK_RUNS` with two same-JD reports | Exit 0. Both candidates present. [Rank log](../../runs/phase2-20261225-OVEgRy/fallback-rank.log) |
| Repository regressions | 155 unit tests passed. 7/7 Campus Eats cases and 28/28 integration runs verified. [Unit log](../../runs/phase2-20261225-OVEgRy/unit.log), [integration log](../../runs/phase2-20261225-OVEgRy/integration.log) |
| Kaggle connection | Both CLI account paths failed at DNS. Three delayed resolver checks also failed. [Retry log](../../runs/phase2-20261225-OVEgRy/kaggle-dns.log) |

No Kaggle jobs were launched and zero GPU hours were used on either account. Current quota could not be queried. Phase 2 is pending private T4 qualification, including a harness case that drives the model worker, supported and failure paths, fresh-process model repeats, latency, memory, schema and thinking-output gates. Local fallback results provide evidence for the notebook wiring only. Samyak's approval is required to use the qualified notebook as his submission.
