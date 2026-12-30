# IICPC AI Interviewer tools and skills plan

This is a setup and research plan for the Asysment track. The track needs a Git repository and a system that runs through the supplied harness. The first development checkpoint can run with Python and Git on Linux. Choose the submission environment after a small local-inference prototype has been measured on T4.

## 1. ChatGPT or Codex plugins

| Plugin/capability | Need | When it earns its place |
| --- | --- | --- |
| GitHub | Optional, highest value once the submission repo exists | Connect it if you want Codex to inspect remote commits, PRs, issues and CI from ChatGPT. Local Git covers committing and history work. The submission requires a Git repository; GitHub is one hosting option. GitHub plugin discovery showed it available and uninstalled at the time of this review. |
| File and workspace tools | Already available for the supplied materials and project documents | Preserve the benchmark checklist, review uploads and compare result artifacts. |
| Web and literature search | Built in, optional for development research | Find prior work, primary model documentation, license terms and methods. Use outside core runtime. Start literature search once there is a specific design question. |
| PDF reading | Already available | Read the supplied statement and external papers. The harness supplies text alongside PDF, so your runtime can use the text directly. |
| Kaggle or Colab | Optional choice of submission environment | Needed only for the selected notebook route. Use its standard notebook workflow. The hackathon does not require a ChatGPT connector to run or submit a notebook. |
| Drive, Notion, messaging, automation, design or project-management plugins | No setup needed for the core project | Keep the solo workflow in the repo and local run artifacts. Add an integration only if the project develops a concrete dependency on it. |
| Candidate sourcing services | Optional bonus only | Choose services only after deciding to attempt the bonus. Assess public access, verification coverage and the service terms before relying on each one. |

The GitHub plugin is a development convenience. Candidate repositories are local clones. Their example URLs are fictional, and production interviews and ranking must work offline. An AI coding assistant is permitted during development. The entrant must author `RESEARCH.md` and `SOLUTION.md` without AI drafting, rewriting or creation. AI-assisted technical docs belong under `doc/`.

## 2. Development and submission dependencies

| Dependency | Classification | Purpose and setup trigger |
| --- | --- | --- |
| Linux or macOS, Python 3.9+, Git on PATH | Required by the supplied harness | Use the harness with its Python standard-library implementation. Python 3.12 and Git were available for the initial audit. Select an exact supported Python version when locking the project. |
| `unzip` and `pdftotext` | Development convenience | Inspect the package and PDF locally. Skip a runtime PDF library initially because `start` receives resume text. |
| Python environment and lockfile | Required in practice once adding dependencies | Use `venv` with a reproducible dependency lock or an equivalent tool. Pin direct and transitive dependencies and model, tokenizer and embedding artifacts by immutable identity. Record the build environment. |
| One local inference runtime if the design uses a model | Needed for model-backed experiments | Compare a lightweight quantized runtime such as llama.cpp or llama-cpp-python with Transformers/PyTorch only if the selected model and T4 path support them. Pick one deployment path after profiling. Begin with a small instruction/code-capable model and a measured context budget. Compare a no-model baseline to expose the benefit. |
| Corresponding artifacts for the chosen model | Needed for model-backed experiments | Local weights with exact revision/checksum, tokenizer/chat template, generation settings and any quantized file identity. Record licenses and distribution conditions for the chosen weight files, especially when baking them into a shared container. |
| `re`, `json`, `pathlib`, `subprocess`, and optionally `sqlite3` | Low-dependency starting point | Traverse Git history and committed code, build deterministic evidence indexes, model interview state, serialize records and keep a local index when useful. |
| Lexical search and optional syntax parsing or embeddings | Optional, driven by retrieval results | Start with path/symbol lookup and lexical retrieval. Add Tree-sitter language parsers only where they improve locating blocks and are pinned with their grammars. Consider pinned local embeddings only if lexical retrieval misses useful code and RAM/VRAM and latency still fit. A standalone vector database has no near-term requirement. |
| `unittest` or pinned `pytest`; optional JSON Schema tooling | Testing setup | Add controlled fixtures, independent content checks and golden or invariant tests. Keep the original harness available to check actual compatibility. Standard-library `unittest` is enough for an initial suite. |
| `resource`, GPU driver telemetry such as `nvidia-smi`, optional backend peak counters | Required measurement capability | Capture peak RAM and VRAM outside harness timing. Measure the whole system, including worker processes. Save raw measurements and hardware/software metadata. |
| Docker and GPU-enabled container runtime | Required for Docker submission only | Use root Dockerfile, offline runtime and read-only candidate data. Confirm GPU passthrough, model packaging size, reproducible image build and cold startup on the evaluation-shaped machine. |
| Kaggle or Colab T4 notebook | Required for the chosen notebook route only | Keep setup reproducible with pinned asset downloads, then run offline. Preserve harness-driven candidate/mode/script and ranking. Kaggle has the stated 30 GB RAM evaluation profile. Colab's stated free profile is about 12 GB RAM. |
| Node.js, JDK, GCC and project build tools | Optional for independent fixture investigation | The harness supplies logs and run results. Source inspection needs Git and text access. Install a source language runtime only for a separate technical experiment that warrants it. |

Environment check from the audit: `python3`, `git`, `unzip` and `pdftotext` ran successfully. `docker` and `nvidia-smi` were not found on the execution PATH. Class and standalone JSON Lines testing can proceed here. Actual T4 timing and the chosen submission route still need direct verification. Samyak can also run the Python/Git harness on CachyOS. Choose Colab or Kaggle for T4 testing if a local GPU is unavailable.

### When to install what

1. **Now:** Python and Git for the kit. Reuse the working environment and run the baseline before adding dependencies.
2. **At the first model benchmark:** Install one pinned local model backend and fetch its exact pinned model artifacts during setup. Test the smallest plausible model, then compare a stronger one only if the quality gap is worth the memory or latency cost.
3. **At packaging:** Provision a T4 run in the chosen environment. Install Docker tooling only for that route. Connect GitHub only if the remote repo workflow needs it.
4. **On measured need:** Add parsers, embeddings, profiling packages or a second runtime only to answer a specific failing benchmark or engineering question.

## 3. Skills to use and capabilities to learn

**ChatGPT/Codex skills.** Existing workspace execution and file handling cover package study, Markdown, tests and profiling. PDF reading is available whenever a paper or the statement needs closer examination. No custom skill installation is necessary at this phase. The [companion benchmark checklist](../AI_INTERVIEWER_BENCHMARK_CHECKLIST.md) is the working reference. Once a repository exists, its project instructions can point to the checklist and the eventual repeatable test command.

| Priority | Engineering skill | First practical exercise |
| --- | --- | --- |
| 1 | Git forensics and attribution | Use history, diffs, tracked source and tests to reconstruct a change. Compare a solo project, a team repository and a bulk import. Keep commit metadata and authorship claims distinct. |
| 1 | Evidence retrieval and citation | Index committed text by repository, path and line span. Resolve the supplied evidence types deterministically. Measure which files or commits a query misses. |
| 1 | Interview state and harness contract | Implement both modes using the same state machine. Preserve the actual asked question and 1-based answer turns. Probe uncertainty and handle zero turns, overrides and early stopping. |
| 1 | Rubric design, calibration and error analysis | Write controlled author/contributor/outsider/ambiguous transcripts. Label WHAT/HOW/WHY/ADAPT evidence and compare false accusations, misses and abstentions. |
| 1 | Local inference and reproducibility | Run and profile one pinned quantized model offline. Use stable context selection and structured outputs. Compare identical fresh-process runs to measure whether outputs are deterministic. |
| 1 | Content-based fairness and input trust | Test equivalent technical content in different styles and independently vary identity cues. Verify synthetic instructions in repository text and answers do not change the evaluation. |
| 2 | Evidence-aware ranking and uncertainty | Build a ranking baseline from reports alone. Test pairwise job-fit preferences, tie handling, uncertainty, input permutations and irrelevant distractors. |
| 2 | Deployment and measurement | Compare preparation versus turn-time workloads. Measure cold startup, per-method latency, peak RAM and VRAM under the actual runtime envelope. |
| 3 | Public-data verification | For the optional bonus, define how a verifiable project or skill claim relates to a role, choose public data sources and verify applicable service terms. |

## 4. Research questions that can make this submission stand out

The organizer asks for depth in one track, independent technical decisions and open-ended experimentation. The strongest first research question is whether **project history and targeted follow-ups help distinguish real contributors from candidates who can describe the same current code**. It ties preparation, interview quality, authorship and trust into one testable idea.

| Question | Baseline versus variant | What to measure |
| --- | --- | --- |
| Which evidence helps discriminate ownership? | README/current code retrieval versus current code plus selectively retrieved commit diffs, tests and failure evidence | Relevant-evidence recall, ability to label contribution scope, false accusation rate, abstention and preparation overhead. |
| How should a ten-question interview adapt? | Fixed area sequence versus selecting a question for the most consequential unresolved claim or requirement | Evidence coverage at a fixed budget, useful follow-ups, override behavior, amount learned per question and time to justified early stop. |
| Does constrained judgment improve trust? | Direct free-text scoring versus extracting technical claims, resolving citations and requiring support before assigning a verdict | Semantic citation support, false accusation and abstention, repeatability, fairness-pair agreement, resistance to input instructions. |
| How does evidence uncertainty affect job fit? | Naive sum of levels versus an interpretable comparison of verified ownership, coverage of concrete requirements and uncertain fields | Agreement with hand-labeled ranking pairs, sensitivity to missing evidence, reason accuracy and deterministic ties. |
| Where is local inference worth spending compute? | Deterministic extraction/retrieval first versus running more tasks through the local model | Improvement in question and assessment quality per latency/VRAM cost, including cold start and longer repos. |

Start with the preparation and interview contract. Compare variants on a small controlled benchmark, observe where the model actually helps, then deepen one promising idea. Useful inputs for the entrant's research include human project deep-dives and work-sample assessment, code and history retrieval, structured grading, abstention, fairness tests, and local model behavior on the intended hardware. Treat model choice and scoring weights as experiment outcomes. This plan and the checklist are project working notes.
