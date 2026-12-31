# Opt-in candidate search

Run from the project root with Python 3.10+ and Git.

```sh
python3 -m bonus.run JOB.md --directory OWNER/REPO --out FOLDER
python3 -m bonus.run JOB.md --public --out FOLDER      # needs BONUS_GITHUB_TOKEN
python3 -m tests.bonus.score
```

Copy [directory-template](directory-template/) into a public GitHub directory
repository and create its `opt-in` label. Anonymous access works.
An optional `BONUS_GITHUB_TOKEN` must be limited to public data.

The command reads the job description, open directory issues, their posting
accounts, and up to three public repositories per consent record. It inspects
up to five records in issue order and checks consent again before including
a result. Closing the issue withdraws consent. Detectable issue updates
invalidate the record because REST does not reliably expose the editor.

The result is a plain-text table and `FOLDER/result.json`. The JSON includes
source-backed requirements, per-requirement evidence, and current consent
expiry. Only `verified_for_review` is a match. Human-review requirements
stay visible. GitHub commit attribution is weaker in an account's own
repository than in a merged pull request. Neither proves who typed the code.
Commit dates and licence/package author notes are advisory.

A refused job makes zero requests. The search uses at most 50 GitHub API
calls (GET, and read-only GraphQL queries with a token) and a 119-second processing deadline. Limits and failed reads produce
`check_incomplete`. A complete check or refusal exits zero. An incomplete
check exits one. Local input or output errors exit two.

`--public` looks at accounts whose own GitHub setting "Available for hire" is
on and reads the setting again before showing a result. GitHub shows it only
to requests with a token. The setting is not consent to this tool, so names
stay off the screen unless `--show-names` is given, and `result.json` is
readable by its owner only. Delete it after use.

With a token the account checks are batched: up to 400 search results, 50
accounts with a counted history, 10 whose code is read. A technology counts as
shown when a line of the account imports it, is written in the language, or
matches a fixed pattern. Requirements that code cannot show, such as "design
patterns" or "Windows", go to a person (`manual_review`). Lines from one very
large commit are shown as `ask_about_it` and never count. The order follows the
share of must-haves shown.

`python3 -m bonus.build_vocabulary` rebuilds `vocabulary.json` from GitHub
Linguist (MIT) and github/explore (CC BY 4.0). Tests on real data are in
`tests/bonus/real/`; their input and output stay in `runs/`.

The command never contacts people, uses a model, checks out or runs repository files, or stores email addresses
in reports. It discards API responses and removes temporary bare clones.
