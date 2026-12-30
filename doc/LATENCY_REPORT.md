# Latency report

Measured on Kaggle, one Tesla T4, Internet Off, through the submission notebook's own last cell. Every interview starts a fresh process. The model loads when the system object is created, before the harness clock starts, and is listed on its own.

Notebook setup, once: 102 s (hash checks and offline installation).

| Candidate | Model load (s) | Preparation (s) | Suggestion mean / max (s) | Question asked mean / max (s) | Answer judged mean / max (s) | RAM (GB) | VRAM (GB) |
|---|---:|---:|---:|---:|---:|---:|---:|
| candidate_01 | 32.97 | 6.99 | 0.01 / 0.01 | 2.80 / 4.60 | 0.92 / 2.21 | 2.39 | 5.76 |
| candidate_02 | 14.68 | 6.03 | 0.00 / 0.01 | 2.56 / 4.70 | 0.86 / 1.87 | 2.38 | 5.76 |
| candidate_03 | 11.90 | 7.85 | 0.01 / 0.01 | 3.09 / 5.02 | 0.88 / 1.95 | 2.36 | 5.76 |
| candidate_04 | 11.92 | 3.27 | 0.00 / 0.01 | 2.34 / 4.44 | 0.71 / 2.02 | 2.36 | 5.76 |
| candidate_05 | 11.68 | 2.90 | 0.00 / 0.01 | 2.97 / 5.85 | 0.91 / 2.51 | 2.35 | 5.76 |
| candidate_06 | 11.76 | 7.13 | 0.00 / 0.01 | 3.06 / 5.57 | 0.89 / 2.31 | 2.38 | 5.76 |
| unseen_01 | 11.60 | 9.38 | 0.00 / 0.00 | 2.30 / 5.09 | 0.65 / 1.78 | 2.35 | 5.76 |
| unseen_02 | 11.75 | 1.33 | 0.01 / 0.01 | 2.91 / 6.51 | 0.90 / 2.26 | 2.34 | 5.76 |
| unseen_03 | 11.65 | 32.83 | 0.00 / 0.01 | 1.76 / 4.72 | 0.75 / 1.77 | 2.35 | 5.76 |
| unseen_04 | 11.78 | 3.89 | 0.01 / 0.01 | 2.28 / 5.02 | 0.65 / 2.11 | 2.36 | 5.76 |
| unseen_05 | 11.58 | 1.13 | 0.00 / 0.01 | 2.35 / 4.56 | 0.52 / 0.87 | 2.36 | 5.76 |
| unseen_06 | 11.78 | 11.75 | 0.02 / 0.09 | 2.24 / 4.86 | 0.90 / 2.02 | 2.39 | 5.76 |
| unseen_07 | 11.59 | 0.07 | 0.00 / 0.01 | 1.59 / 3.94 | 0.41 / 0.75 | 2.34 | 5.76 |

- Limits: preparation 600 s, every other call 20 s. Longest preparation here: 32.8 s. Slowest other call in these interviews, which use short scripted answers: 6.51 s.
- The model writes its first notes about the code in the `asked` call. With the kit's harness the answer box appears after that call, so a person waits for both columns: once before typing and once after the answer.
- `candidate_0N` are the kit's samples. `unseen_0N` are our own test candidates, including Flask and Gson.
- RAM is the whole process tree with the notebook kernel. VRAM is the device total from `nvidia-smi`, sampled every 0.25 s.
