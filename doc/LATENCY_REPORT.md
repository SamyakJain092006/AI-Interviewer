# Latency report

Measured on Kaggle, one Tesla T4, Internet Off, through the submission notebook's own last cell. Every interview starts a fresh process. The model loads when the system object is created, before the harness clock starts, and is listed on its own.

Notebook setup, once: 100 s (hash checks and offline installation).

| Candidate | Model load (s) | Preparation (s) | Suggestion mean / max (s) | Question asked mean / max (s) | Answer judged mean / max (s) | RAM (GB) | VRAM (GB) |
|---|---:|---:|---:|---:|---:|---:|---:|
| candidate_01 | 30.01 | 8.22 | 0.00 / 0.01 | 5.02 / 9.38 | 1.69 / 7.42 | 2.23 | 6.36 |
| candidate_02 | 14.18 | 6.45 | 0.00 / 0.00 | 3.79 / 8.09 | 0.90 / 2.05 | 2.24 | 6.36 |
| candidate_03 | 12.17 | 9.70 | 0.00 / 0.01 | 4.38 / 7.03 | 0.92 / 1.80 | 2.25 | 6.37 |
| candidate_04 | 12.21 | 3.37 | 0.00 / 0.00 | 3.73 / 6.92 | 0.68 / 1.31 | 2.25 | 6.37 |
| candidate_05 | 12.09 | 8.30 | 0.00 / 0.01 | 3.77 / 8.95 | 1.11 / 2.18 | 2.25 | 6.36 |
| candidate_06 | 12.24 | 8.92 | 0.00 / 0.01 | 4.44 / 9.74 | 0.97 / 2.76 | 2.25 | 6.37 |
| unseen_01 | 12.14 | 4.64 | 0.00 / 0.00 | 2.99 / 6.77 | 0.58 / 1.29 | 2.25 | 6.37 |
| unseen_02 | 11.98 | 5.40 | 0.01 / 0.01 | 4.07 / 8.86 | 1.01 / 2.20 | 2.24 | 6.36 |
| unseen_03 | 12.15 | 12.99 | 0.00 / 0.01 | 3.67 / 8.76 | 1.12 / 2.72 | 2.24 | 6.36 |
| unseen_04 | 11.97 | 5.97 | 0.00 / 0.01 | 3.46 / 8.58 | 0.70 / 2.19 | 2.24 | 6.36 |
| unseen_05 | 12.09 | 1.51 | 0.00 / 0.01 | 3.69 / 7.57 | 0.59 / 0.99 | 2.24 | 6.36 |
| unseen_06 | 12.09 | 4.99 | 0.01 / 0.05 | 3.01 / 7.63 | 1.82 / 10.21 | 2.23 | 6.36 |
| unseen_07 | 11.92 | 0.07 | 0.00 / 0.00 | 2.57 / 4.16 | 0.92 / 4.39 | 3.07 | 6.36 |

- Limits: preparation 600 s, every other call 20 s. Longest preparation here: 13.0 s. Slowest other call: 10.21 s.
- The model writes its first notes about the code in the `asked` call. With the kit's harness the answer box appears after that call, so a person waits for both columns: once before typing and once after the answer.
- `candidate_0N` are the kit's samples. `unseen_0N` are our own test candidates, including Flask and Gson.
- RAM is the whole process tree with the notebook kernel. VRAM is the device total from `nvidia-smi`, sampled every 0.25 s.
