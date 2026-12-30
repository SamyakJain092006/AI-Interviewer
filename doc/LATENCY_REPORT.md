# Latency report

Measured on Kaggle, one Tesla T4, Internet Off, through the submission notebook's own last cell. Every interview starts a fresh process. The model loads when the system object is created, before the harness clock starts, and is listed on its own.

Notebook setup, once: 99 s (hash checks and offline installation).

| Candidate | Model load (s) | Preparation (s) | Suggestion mean / max (s) | Question asked mean / max (s) | Answer judged mean / max (s) | RAM (GB) | VRAM (GB) |
|---|---:|---:|---:|---:|---:|---:|---:|
| candidate_01 | 35.89 | 7.64 | 0.01 / 0.01 | 2.48 / 4.51 | 0.91 / 2.20 | 2.38 | 5.76 |
| candidate_02 | 14.15 | 5.95 | 0.00 / 0.01 | 2.19 / 4.17 | 0.71 / 1.84 | 3.12 | 5.76 |
| candidate_03 | 11.61 | 8.63 | 0.01 / 0.01 | 2.71 / 4.57 | 0.83 / 1.92 | 2.36 | 5.76 |
| candidate_04 | 11.53 | 3.22 | 0.00 / 0.01 | 2.57 / 4.02 | 0.67 / 1.97 | 2.39 | 5.76 |
| candidate_05 | 11.49 | 3.93 | 0.00 / 0.01 | 2.60 / 5.17 | 0.87 / 2.45 | 2.35 | 5.76 |
| candidate_06 | 11.62 | 8.05 | 0.01 / 0.01 | 2.68 / 4.96 | 0.78 / 2.26 | 2.38 | 5.76 |
| unseen_01 | 11.57 | 9.29 | 0.00 / 0.00 | 2.03 / 4.40 | 0.59 / 1.73 | 2.35 | 5.76 |
| unseen_02 | 11.44 | 1.34 | 0.01 / 0.01 | 2.98 / 5.65 | 0.89 / 2.19 | 2.34 | 5.76 |
| unseen_03 | 11.88 | 32.99 | 0.00 / 0.01 | 1.80 / 4.20 | 0.80 / 1.73 | 2.35 | 5.76 |
| unseen_04 | 11.56 | 3.90 | 0.01 / 0.01 | 2.01 / 4.54 | 0.63 / 2.06 | 2.36 | 5.76 |
| unseen_05 | 11.76 | 1.13 | 0.00 / 0.01 | 2.06 / 3.94 | 0.48 / 0.85 | 2.37 | 5.76 |
| unseen_06 | 11.60 | 11.84 | 0.02 / 0.09 | 2.09 / 4.34 | 0.83 / 1.98 | 2.39 | 5.76 |
| unseen_07 | 11.61 | 0.07 | 0.00 / 0.01 | 1.40 / 3.46 | 0.34 / 0.72 | 2.34 | 5.76 |

- Limits: preparation 600 s, every other call 20 s. Longest preparation here: 33.0 s. Slowest other call: 6.29 s.
- The model writes its first notes about the code in the `asked` call. With the kit's harness the answer box appears after that call, so a person waits for both columns: once before typing and once after the answer.
- `candidate_0N` are the kit's samples. `unseen_0N` are our own test candidates, including Flask and Gson.
- RAM is the whole process tree with the notebook kernel. VRAM is the device total from `nvidia-smi`, sampled every 0.25 s.
