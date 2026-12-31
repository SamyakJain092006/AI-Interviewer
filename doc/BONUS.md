# Bonus feature: from a job description to verified candidates

All context for the optional bonus feature in one place. Facts and decisions, collected by Claude Code. Full research with sources: `AI_INTERVIEWER_BONUS_RESEARCH_2026-12-28.md`.

## What the problem statement asks (up to 10 extra points)
- Given a vague job description, refuse it as too vague, with the reason, **or** extract the must-have and good-to-have requirements.
- Search the internet for candidates worth reaching out to, and verify each one found.
- It may use the internet, and it runs separately from the interviews. Only publicly available information.
- `RESEARCH.md` must say which services are looked up, what their terms allow, and how a candidate is verified. **Samyak writes that text.** Judges look at how sound the pipeline is more than at polish.

## Decisions
| Date | Decision | By |
|---|---|---|
| 28 Dec 2026 | Build option A: search only people who agreed to be listed in a public GitHub directory. Separate notebooks, separate folder `bonus/`, this file for the context | Samyak |
| 28 Dec 2026 | Also search public GitHub profiles, without waiting for volunteers (option B). A and B become two sources of the same pipeline | Samyak |
| 28 Dec 2026 | The tool never contacts anybody, and never stores or prints an e-mail address | design rule |

## Options compared
| Option | Finds people through | Strength | Weakness |
|---|---|---|---|
| **A. Volunteers (chosen, source 1)** | Issues that people open themselves in a public directory repository | Clear consent for this purpose | Small pool |
| **B. "Available for hire" (chosen, source 2)** | A public setting of the GitHub profile | Really wide search | Switching it on is not consent to this tool. Bios and settings go stale |
| C. Search by meaning | A plus a local embedding model | Finds other wording | More to go wrong. Only if it beats keywords on the frozen cases |
| D. Many websites | GitHub, GitLab, package registries and more | Reach | Many terms, easy to merge two different people |

Not used at all: LinkedIn, Kaggle, Devpost, Codeforces, GH Archive, Codeberg, Software Heritage. Reasons and quotes are in the research file.

## GitHub's terms, the ones that decide the design
Read on 28 December 2026: [Acceptable Use Policies](https://docs.github.com/en/site-policy/acceptable-use-policies/github-acceptable-use-policies), sections 7 and 8.
- "You may not use information from the Service (whether scraped, collected through our API, or obtained otherwise) for spamming purposes, including for the purposes of sending unsolicited emails to users or selling personal information, such as to recruiters, headhunters, and job boards."
- "If you collect any personal information from the Service, you agree that you will only use that personal information for the purpose for which that User has authorized it."

What follows for the design: a record names the purpose the person agreed to and an end date; the record is read again right before a result is shown; a closed or expired record is dropped; no e-mail, no contact, no resale; the official API only.

## Pipeline
1. **Read the job description.** Refuse it, with a reason and one question that would make it usable, when no requirement can be checked. Otherwise list must-have, good-to-have and unspecified requirements, each with the sentence it comes from. Things that code cannot show (years, place, soft skills) are marked for a person.
2. **Find.** Search the open records of the directory for the requirements. No search at all for a refused job description.
3. **Verify the record.** Consent, purpose, end date, and that the GitHub account that opened the record is the account whose work is shown.
4. **Verify the work.** GitHub links commits to an account; `git blame` says which current lines come from those commits. Only such lines count. Each requirement is `supported` with file, lines and commit, `missing`, or `manual_review`.
5. **Report.** `verified_for_review`, `missing_evidence`, `attribution_uncertain`, `ineligible` or `check_incomplete`. Only the first is a match. No score, no ranking by stars, followers or activity.

The judge of the interview system is not needed here: fixed rules decide, so a repeat gives the same result for the same data.

## Source 2: public profiles, first trial (28 December 2026)
Read-only GitHub API calls. The result lists stay on Samyak's computer; this file holds totals only, because the people did not ask to be named here.

1. Seven searches for repositories by language and topic: 3 to 300 stars, active since August 2026, no forks, no archives. 118 personal accounts.
2. Kept only accounts whose own public setting "Available for hire" is on (`hireable: true` in the API): **31 of 118**.
3. Project rules, written before looking: README, licence, tests, at least 30 commits by the owner's account, at least 80% of all commits by that account, 5 to 400 code files. **12 of 32 repositories** meet every rule.

What this shows: the setting is readable, and it leaves a useful pool. What it does not show: whether the code fits a job or whether the owner wrote it. Step 4 of the pipeline checks that.

Rules for this source, on top of the others:
- Only accounts with the setting on. It is read again just before a result is shown.
- The setting is a public signal that a person is open to work. It is **not** consent to this tool. Section 8 of GitHub's policies ties personal information to what the user has authorized, so the tool keeps only the account name, links to the public code and the setting, for one run, and deletes the rest. A person decides whether to write to anybody, outside the tool.
- Stars and followers never decide and are not shown as quality. The star range above only kept the first search small.
- Reports with real accounts are not committed, published or shown in the public notebook. The public demo uses source 1 or made-up cases.

## Pass rules, fixed before the first test
- 30 job descriptions, 15 usable and 15 too vague, labelled by a second reader: at most 2 of 15 wrongly refused, at most 2 of 15 wrongly accepted, no invented must-have.
- 20 candidate and requirement pairs, 10 supported and 10 negative or unclear (namesake, bot, copied code, back-dated commits, missing evidence, withdrawn record): at least 8 of 10 found, **no wrong pass**, every cited line reproducible.
- No network call for a refused job description. Right status when GitHub limits the calls. A live run stays under 50 API calls and 120 seconds.

## Results so far (28 December 2026)
**Frozen cases** (`python3 -m tests.bonus.score`): job descriptions 15 of 15 usable ones accepted and 15 of 15 vague ones refused, no invented must-have. Candidates 10 of 10 found, 10 of 10 negatives rejected, no wrong pass, every line reproducible. **Read with care:** Codex wrote the cases and the code, and no second reader has labelled them yet, so this is not the evidence that the pass rules ask for.

**Live, source 2**, three practice job descriptions:

| Job | Result | API calls | Seconds |
|---|---|---:|---:|
| Vague ("rockstar engineer") | Refused, with the reason and one question | 0 | under 1 |
| Rust command line tools | 1 verified account | 24 | about 24 |
| Python backend with REST APIs | 1 verified account, 1 left out | 32 | about 29 |

All six cited lines were compared with GitHub: the line exists and its commit belongs to the account.

**What only the live run showed**
- GitHub's commit filter takes a login. The code passed the numeric id, got nothing back, and the fake replies in the tests had the same mistake. Every real candidate came out as "missing".
- "Available for hire" is visible only to requests with a token.
- A project of more than 60 commits or 100 files made the check give up. It now reads up to 300 commits and 400 files, stops when every requirement has a place, and says so when it did not read everything.

**Weak points**
- Evidence is one line that shows a word or a call. "Command line" was supported by a line that starts another program. It shows use, not skill.
- Very few accounts per run (at most 4 read in full), to stay under 50 calls.

## Known limits
- GitHub links a commit to an account by its e-mail address, and anyone can write any address into a commit. A merged pull request in somebody else's repository is stronger evidence than a commit in one's own.
- Code shows what somebody has built in public. It says nothing about private work, and it does not show that they typed it alone or without AI.
- Source 1 is small and people choose to be in it. Source 2 misses everybody who never switched the setting on, 87 of 118 accounts in the trial.

## Status, 29 December 2026
| Part | State |
|---|---|
| Research | Done |
| Reading job descriptions | Public vocabulary and fixed rules. On 50 sealed real ads two of five limits met, see the second round |
| Search and verification of public profiles | Works live. No claim by another account passed (0 of 187). 65% of true claims confirmed, 70% was the aim |
| Source 1 (volunteers in a public directory) | Works on made-up cases. Needs a directory repository that Samyak creates. Optional |
| Independent review of the code | Done by Codex on 29 December: 10 findings. Fixed: 2, 3, 6, 7, 8, 9 and the main part of 1 and 5. Kept as known limits: 4 (GitHub links a commit by e-mail) and 10 (a clone holds e-mail addresses for some seconds in memory) |
| Notebook `ai-interviewer-bonus` | Private, Internet On, no GPU. Runs on Kaggle with made-up accounts |
| GitHub token for a live run in the notebook | **Needs Samyak**: a fine-grained token with read access to public repositories only, as Kaggle secret `BONUS_GITHUB_TOKEN` |
| Text for `RESEARCH.md` | **Samyak writes it** |

## Second round: tests on real data (rules written 29 December 2026, 15:00, before any result)
The frozen cases above were written by the same model as the code. This round uses data that nobody wrote for this tool.

**Test A, reading job descriptions.** 100 real software job ads (Wyrich and Montgomery, CC BY 4.0, [Zenodo 17878061](https://zenodo.org/records/17878061)). 50 for development, 50 sealed until the reader is frozen, split by a hash. Two Codex sessions that see neither each other nor the tool mark, for each ad, the technologies and coding practices asked for, with must, good or unspecified, and whether anything can be checked in public code. The authors of the dataset had people label every line; a requirement taken from a line that people marked as culture, benefits or company description counts as wrong.
Each ad also has a **vague twin**: the same ad without the lines in which either reader found a technology. A twin must be refused. (Made precise before scoring: a reader marks a term once, so every other line that contains a marked term is taken out as well.)

| On the 50 sealed ads, once | Limit |
|---|---|
| Usable ads refused | at most 10% |
| Vague twins accepted | at most 10% |
| Must-have technologies found (both readers agree on them) | at least 70% |
| Extracted technologies that a reader also marked | at least 85% |
| Priority the same as the readers', where both agree | at least 80% |
| Requirement words not in the ad | none |

Three readers are compared on the development ads: the present word list; a wide public vocabulary; a local model whose every item must be a quotation. The simplest one within 5 points of the best on must-haves, and inside the other limits, is taken.

**Test B, verifying people.** Real public repositories, with the truth known by construction: the account's own work; the same repository claimed by another account; a technology that is not there according to an independent source. No wrong claim may pass (at most 1 in 50 for a missing technology), and at least 70% of the true ones must. Accounts stay in local files.

**Test C, is the verification worth it?** For the same job descriptions, the leads that a plain GitHub search would hand over, against what is left after verification, with the reasons.

**Frozen for test B, 29 December, 15:52, before the sealed projects were touched:** the code of this commit. Two rules made precise on the development projects: a library counts as a true claim when the author's package file declares it **and** a plain text search finds it on an import line; a language counts as absent when no file has its ending. Every absent technology that passes is read by hand. The 70% of true claims is read over languages and libraries together, confirmed ones only. Five of the 40 sealed projects belong to accounts of the development set and are left out, so 35 count.

**Test A, choice of the reader (29 December, 16:20), 50 development ads.** The two readers agree on 84% of the terms.

| Reader | Usable refused | Vague twins accepted | Must-haves found | Extracted and also marked | Priority same |
|---|---|---|---|---|---|
| The reader of the first round | 2% | 28% | 35% | 79% | 29% |
| Word list, with real headings and phrases | 10% | 2% | 56% | 89% | 86% |
| **Public vocabulary and the word list** | 8% | 10% | 70% | 89% | 84% |
| Local model (Qwen 3.5 9B), every item a quotation | 8% | 52% | 79% | 46% | 70% |

The model finds most, but lists "performance", "people" or "Europe" as well and accepts half of the vague ads, so it is outside the limits. Taken: the public vocabulary. The model first numbered its own list instead of the lines of the ad; its saved answers were read again with a more tolerant rule. **Frozen here, before the sealed ads are scored.**

**Test A, sealed ads, scored once (29 December, 16:16): the new reader misses three of its limits.**

| 50 sealed ads | First version | New reader | Limit | |
|---|---|---|---|---|
| Usable ads refused | 12% (6 of 49) | 16% (8 of 49) | 10% | **missed** |
| Vague twins accepted | 28% | 10% (5 of 50) | 10% | met |
| Must-haves found | 32% | 60% (215 of 358) | 70% | **missed** |
| Extracted and also marked | 77% | 83% (343 of 414) | 85% | **missed** |
| Priority same | 25% | 84% | 80% | met |

What it shows: the word list was widened while looking at the development ads, and 10 points of its must-haves do not carry over. The frozen cases of the first round (15 of 15) had said nothing about real ads.

**Test B, verifying people.** Truth from GitHub's language statistics, the authors' own package files and the files in each commit.

| | First version, 40 development projects | New, same projects | **New, 35 sealed projects, once** | Limit |
|---|---|---|---|---|
| Projects that could be read | 35 | 39 | 35 of 35 | |
| Own languages confirmed | 85% | 88% | 87% (46 of 53) | |
| Own libraries confirmed | 3% | 45% | 56% (73 of 130) | |
| True claims confirmed, together | | | **65% (119 of 183)** | 70%, **missed** |
| Found only in one very large commit, "ask about it" | | | another 26 | |
| Missing technology passed | 7 of 388 | 2 of 428 | 2 of 389 | 1 in 50, met |
| Claims of another account passed | 0 of 170 | 0 of 186 | **0 of 187** | none, met |

Both passes in the sealed set are real lines by the account: Django in a file of test data, `sqlite3` in a benchmark script. A name in test data is weak evidence, so a person should look at the file.

What the development projects taught, each now a test: only the newest 300 commits of an account were known, so older lines looked like somebody else's; "API" in `dom-accessibility-api` counted as an API; an import inside a string counted; "motor" in a Java package counted as MongoDB; ordinary libraries could not be shown at all. A guess that did not help: reading the files that mention a technology first (46% before, 45% after).

**Test C, is the verification worth it?** Six real job ads of the development half, live, 29 December. The limits: 50 calls, 120 seconds.

| | Plain GitHub search, first 10 accounts each | This tool |
|---|---|---|
| Accounts | 60 | 1,272 in the search results, 54 read |
| Open to work | 15 | all |
| Mostly their own project | 20 | all |
| At least half of the must-haves in their own lines | 23 | 18 |
| **All three** | **3** | **18**, 7 of them with every must-have |
| Time and calls per ad | | 18 to 99 s, 13 to 50 calls |

Limits of test C: the tool itself judged both columns, and nobody asked the people or an employer whether the match is useful.

## Combined with version 2.4 (31 December 2026)
Version 2.4 of the interview system changed code that the bonus also uses, so the tests on real data were repeated. This is a check for damage, not a new sealed test: the data had been opened on 29 December.

| | 29 December | Combined | Limit |
|---|---|---|---|
| Sealed ads: usable ones refused | 16% | 16% (8 of 49) | 10%, missed |
| Sealed ads: vague twins accepted | 10% | 10% (5 of 50) | 10%, met |
| Sealed ads: must-haves found | 60% | 60% (215 of 358) | 70%, missed |
| Sealed ads: extracted and also marked | 83% | 83% (343 of 414) | 85%, missed |
| Sealed ads: priority same | 84% | 84% (271 of 323) | 80%, met |
| Development ads: vague twins accepted | 10% | 12% (6 of 50) | 10%, missed |
| Projects read | 35 of 35 | 35 of 35 | |
| True claims confirmed | 65% (119 of 183) | 66% (120 of 183) | 70%, missed |
| Missing technology passed | 2 of 389 | 2 of 389 | 1 in 50, met |
| Claims of another account passed | 0 of 187 | 0 of 187 | none, met |

A first run read only 2 of 35 projects. The failures lay in one unbroken stretch across two runs, and the repeat read all 35, so a connection outage is the likely cause. The tool reported them as not read and passed nobody. 470 unit tests pass (4 skipped), 45 of them for the bonus.
