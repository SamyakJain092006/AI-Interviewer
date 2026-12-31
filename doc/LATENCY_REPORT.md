# Latency report

Measured on Kaggle, one Tesla T4, Internet Off, through the submission notebook's own last cell. Every interview starts a fresh process. The model loads when the system object is created, before the harness clock starts, and is listed on its own.

Notebook setup, once: 96 s (hash checks and offline installation).

| Candidate | Model load (s) | Preparation (s) | Suggestion mean / max (s) | Question asked mean / max (s) | Answer judged mean / max (s) | RAM (GB) | VRAM (GB) |
|---|---:|---:|---:|---:|---:|---:|---:|
| candidate_01 | 31.05 | 6.94 | 0.01 / 0.01 | 2.67 / 4.51 | 0.92 / 2.21 | 2.39 | 5.76 |
| candidate_02 | 13.38 | 6.03 | 0.00 / 0.01 | 2.44 / 4.37 | 0.86 / 1.87 | 2.38 | 5.76 |
| candidate_03 | 11.33 | 7.49 | 0.01 / 0.01 | 2.57 / 4.34 | 0.83 / 1.85 | 2.36 | 5.76 |
| candidate_04 | 11.41 | 3.20 | 0.00 / 0.01 | 2.01 / 3.93 | 0.68 / 1.93 | 2.36 | 5.76 |
| candidate_05 | 11.26 | 2.81 | 0.00 / 0.01 | 2.49 / 5.00 | 0.86 / 2.39 | 2.35 | 5.76 |
| candidate_06 | 11.26 | 6.95 | 0.00 / 0.01 | 2.61 / 4.73 | 0.85 / 2.21 | 2.39 | 5.76 |
| unseen_01 | 11.29 | 9.12 | 0.00 / 0.01 | 1.95 / 4.20 | 0.62 / 1.70 | 2.36 | 5.76 |
| unseen_02 | 11.35 | 1.34 | 0.01 / 0.01 | 2.48 / 5.45 | 0.86 / 2.15 | 2.34 | 5.76 |
| unseen_03 | 11.47 | 31.73 | 0.00 / 0.01 | 1.54 / 4.05 | 0.71 / 1.70 | 2.36 | 5.76 |
| unseen_04 | 11.52 | 3.94 | 0.01 / 0.01 | 1.92 / 4.41 | 0.62 / 2.02 | 2.36 | 5.76 |
| unseen_05 | 11.48 | 1.11 | 0.00 / 0.01 | 1.94 / 3.79 | 0.50 / 0.83 | 2.37 | 5.76 |
| unseen_06 | 11.45 | 11.47 | 0.02 / 0.08 | 1.94 / 4.19 | 0.87 / 1.94 | 2.39 | 5.76 |
| unseen_07 | 11.43 | 0.07 | 0.00 / 0.01 | 1.34 / 3.31 | 0.40 / 0.71 | 2.35 | 5.76 |

- Limits: preparation 600 s, every other call 20 s. Longest preparation here: 31.7 s. Slowest other call in these interviews, which use short scripted answers: 5.51 s.
- The model writes its first notes about the code in the `asked` call. With the kit's harness the answer box appears after that call, so a person waits for both columns: once before typing and once after the answer.
- `candidate_0N` are the kit's samples. `unseen_0N` are our own test candidates, including Flask and Gson.
- RAM is the whole process tree with the notebook kernel. VRAM is the device total from `nvidia-smi`, sampled every 0.25 s.
