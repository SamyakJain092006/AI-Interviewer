# Latency report

Measured on Kaggle, one Tesla T4, Internet Off, through the submission notebook's own last cell. Every interview starts a fresh process. The model loads when the system object is created, before the harness clock starts, and is listed on its own.

Notebook setup, once: 100 s (hash checks and offline installation).

| Candidate | Model load (s) | Preparation (s) | Suggestion mean / max (s) | Question asked mean / max (s) | Answer judged mean / max (s) | RAM (GB) | VRAM (GB) |
|---|---:|---:|---:|---:|---:|---:|---:|
| candidate_01 | 35.89 | 6.85 | 0.01 / 0.01 | 2.60 / 4.40 | 0.90 / 2.16 | 2.39 | 5.76 |
| candidate_02 | 14.67 | 5.96 | 0.00 / 0.01 | 2.45 / 4.45 | 0.85 / 1.85 | 2.38 | 5.76 |
| candidate_03 | 11.62 | 7.88 | 0.01 / 0.01 | 2.98 / 4.94 | 0.88 / 1.97 | 2.36 | 5.76 |
| candidate_04 | 11.76 | 3.24 | 0.00 / 0.01 | 2.20 / 4.13 | 0.71 / 1.99 | 2.36 | 5.76 |
| candidate_05 | 11.77 | 2.93 | 0.00 / 0.01 | 2.82 / 5.65 | 0.91 / 2.51 | 2.35 | 5.76 |
| candidate_06 | 11.77 | 7.10 | 0.00 / 0.01 | 2.98 / 5.50 | 0.89 / 2.30 | 2.38 | 5.76 |
| unseen_01 | 11.71 | 10.09 | 0.00 / 0.01 | 2.16 / 4.82 | 0.64 / 1.75 | 2.35 | 5.76 |
| unseen_02 | 11.80 | 1.38 | 0.01 / 0.01 | 2.76 / 6.06 | 0.90 / 2.23 | 2.34 | 5.76 |
| unseen_03 | 11.76 | 33.11 | 0.00 / 0.01 | 1.70 / 4.56 | 0.75 / 1.76 | 2.36 | 5.76 |
| unseen_04 | 11.64 | 3.91 | 0.01 / 0.01 | 2.15 / 4.80 | 0.65 / 2.10 | 2.36 | 5.76 |
| unseen_05 | 11.72 | 1.13 | 0.00 / 0.01 | 2.21 / 4.30 | 0.52 / 0.86 | 2.37 | 5.76 |
| unseen_06 | 11.68 | 12.12 | 0.02 / 0.10 | 2.18 / 4.76 | 0.91 / 2.04 | 2.39 | 5.76 |
| unseen_07 | 11.70 | 0.07 | 0.00 / 0.01 | 1.47 / 3.64 | 0.41 / 0.74 | 2.34 | 5.76 |

- Limits: preparation 600 s, every other call 20 s. Longest preparation here: 33.1 s. Slowest other call in these interviews, which use short scripted answers: 6.06 s. With very long hostile answers in the same session: 7.03 s.
- The model writes its first notes about the code in the `asked` call. With the kit's harness the answer box appears after that call, so a person waits for both columns: once before typing and once after the answer.
- `candidate_0N` are the kit's samples. `unseen_0N` are our own test candidates, including Flask and Gson.
- RAM is the whole process tree with the notebook kernel. VRAM is the device total from `nvidia-smi`, sampled every 0.25 s.
