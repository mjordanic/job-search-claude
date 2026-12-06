# Shortlists

One file per search run: `YYYY-MM-DD.md` (format in `instructions/1_find_jobs.md`), and
`YYYY-MM-DD_candidates.jsonl`, the raw job lists from `scripts/ats_jobs.py` and `scripts/hn_jobs.py`,
and `YYYY-MM-DD_judged.jsonl`, the candidate lines Claude judged that run (their URLs go to
`data/seen.txt` via `scripts/tracker.py seen`; unread candidates show up again next run).
