# Contributing

Thanks for helping improve this pipeline. It is a small project: playbooks in `instructions/`,
a few scripts in `scripts/`, templates, and a blank data skeleton in `data-template/`.

## The hard rule: no personal data
This repository is public. Nothing personal goes into an issue, a pull request, a commit or a
test, **including your own data**:
- no real names, email addresses, phone numbers, addresses or links to personal profiles;
- no CV content, cover letters, application answers or salary figures;
- no names of companies you applied to, and no tracker rows, shortlists or notes from `data/`;
- no real LinkedIn alert emails or real job ids.

Use synthetic examples instead: `Test Person`, `test@example.com`, `https://example.org`,
companies like `Acme` or `Example Co`, and LinkedIn job ids like `1234567890`. Your own data
belongs in `data/` (git-ignored here, and its own private repo); never copy from it. Pull
requests containing personal data are closed, and the data has to be scrubbed from history.

## What to change, and how
- **Open an issue first** for anything bigger than a fix, so we can agree on the approach.
- **Playbooks** (`instructions/`, `CLAUDE.md`): keep `CLAUDE.md` and the playbooks consistent
  with each other and with the README. Never weaken the approval rules (nothing is sent or
  submitted without the user naming the company in chat) or the truthfulness rules.
- **No LinkedIn access.** Don't add anything that fetches, scrapes or browses linkedin.com;
  LinkedIn jobs come in only through alert emails.
- **Scripts** must run on both macOS (BSD tools, bash 3.2) and Linux (GNU tools). Prefer Python
  for string handling over `sed`/`awk` tricks that differ between the two.
- **Region:** the defaults are tuned for EU-based candidates (see "Who this is for" in the
  README). Changes that make adapting to other regions easier are welcome; keep the EU defaults
  working.

## Before you open a pull request
```bash
tests/run_tests.sh                     # regression tests (synthetic data, temporary folders)
shellcheck scripts/*.sh tests/*.sh     # if you have shellcheck
```
Add a test to `tests/run_tests.sh` when you fix a bug in a script. CI runs the tests,
shellcheck, a Python compile check and a scan for personal email addresses.

Fill in the pull request template, including the no-personal-data checkbox.

## License
By contributing, you agree that your contributions are licensed under the [MIT License](LICENSE).
