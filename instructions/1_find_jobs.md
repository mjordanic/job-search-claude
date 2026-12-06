# Step 1: Find jobs

Goal: a short list of jobs that fit the profile (`data/profile/profile.md`), scored and deduplicated.

## Sources
Read `data/profile/sources.md`: it lists where this user's jobs are and how to read each
source. Work through every row. Always:
- **Alert emails** (every `alert email:` row): run `instructions/1b_alert_emails.md` first.
  It only finds each alert job on the employer's site. Its `resolved` jobs
  (`python3 scripts/alert_emails.py show resolved`) join the candidate list below, with
  `source=<inbox source>-alert` (e.g. `linkedin-alert`), `url=<external_url>` and the board
  link, if any, in `notes`. This step scores, shortlists and records them like every other
  job (procedure steps 2–7).
- **LinkedIn**: never accessed directly. If the user pastes a LinkedIn link, take company +
  title from their message and find the posting elsewhere (`1b_alert_emails.md`, section 3).
- **Scripts** named in `sources.md`: `scripts/ats_jobs.py` lists a company's open jobs from
  its Greenhouse, Lever, Ashby or Workable board
  (`python3 scripts/ats_jobs.py greenhouse:acme ashby:example-labs https://jobs.lever.co/example-co`;
  a board that fails is reported and the others still print); `scripts/hn_jobs.py` prints
  every post of the latest Hacker News "Who is hiring?" thread in full.

  **The scripts fetch; you judge.** `hn_jobs.py` and `ats_jobs.py` do not filter by title,
  age, work mode or location. Their output is a candidate list: read it and judge each job
  against the profile (title fit, work mode and location rules, hard filters) as you would a
  job board page, then open the posting itself for the ones that may fit (see "Reading postings").

Search terms: build them from the profile's target titles, work mode and location (and the
languages the ads may be written in). Include country-restricted remote roles only if
`data/profile/profile.md` puts them in scope.

### Setting up the sources
Only when `data/profile/sources.md` is missing or has no rows beyond the three standard ones,
and has no `Extra sources: declined` line.
Before searching, ask the user for their field, location and work mode (if the profile does
not already say). Propose 8–15 sources that fit: national and field-specific boards, their
alert emails, employers' careers pages, feeds. Try each once (does it answer? does it have a
feed? is it alert-email only?), then write the table in `data/profile/sources.md` with the
user: one row per source, how to read it, and notes (search terms, what worked). If the user
chooses to keep only the standard rows, write the line `Extra sources: declined` into
`sources.md` so setup is not offered again.

## Target companies
Listed in `data/profile/profile.md` ("Target companies"); check each careers page every run
(through `scripts/ats_jobs.py` when the profile names the company's ATS board).

## Reading postings (keep each read small)
Every page you read stays in the conversation and is re-sent on every later turn, so read
postings as text and ask only for what you need:
- **WebFetch first**, with a precise question instead of "summarise this page", e.g.
  "Return: company, role title, location / remote rules (quote the sentence), posting date,
  must-haves, nice-to-haves, salary, how to apply (email address, ATS link or form), and
  quote any sentence about citizenship, clearance, export control or contractors."
- **Browser only when WebFetch gets no ad text** (JavaScript-only pages): read it with
  `get_page_text`, never with screenshots.

## Procedure
1. Don't read `data/applications.csv` in full. Append the scripts' output (`ats_jobs.py`, `hn_jobs.py`) to
   `data/shortlists/YYYY-MM-DD_candidates.jsonl` (`>>`) and drop the jobs seen before:
   `python3 scripts/tracker.py dedupe data/shortlists/YYYY-MM-DD_candidates.jsonl`
   It drops only a job whose URL is already in the tracker or in `data/seen.txt` (the URLs of
   candidates judged in earlier runs, step 8). A job with the same company + role as a tracker
   row but a different URL (e.g. another location's posting) is kept with a `"known"` note
   naming that row, e.g. `"known": "id 12 skipped: US only"`: judge whether it is the same job
   or one worth a new row. HN lines carry no company or role, so they never get that note: for
   each HN post you consider, and for a job found by hand, run
   `python3 scripts/tracker.py dedupe --url <url> --company "<Company>" --role "<Role>"`
   with company and role taken from the post's first line (exit 1 if its URL is already known;
   exit 0 otherwise, naming any row with the same company + role). That is how a monthly HN
   repost (new item id) is recognised.
2. Collect 20–40 new candidate postings. For each, read the posting itself (not just the board
   snippet or the script's line; see "Reading postings") and extract: company, role, URL, location/remote rules, posting date,
   must-have requirements, nice-to-haves, salary (if given), apply channel (email / ATS / form).
3. Drop: duplicates, postings older than ~30 days, anything hitting a **hard filter**.
   When remote eligibility is unclear (e.g. "Remote" with no region), keep it, but mark it `remote: unclear`.
   Remote limited to the US or to one European country, if the profile allows it: keep it and mark it
   `remote: <country> only (B2B)`, unless it hits a legal-reason hard filter (citizenship,
   clearance, export control, "no contractors / W-2 only", etc.). Score it like any other remote role.
4. Quick company check (1–2 searches): stage / funding, size, domain, anything alarming (layoffs, shutdown).
5. Score each with the rubric in `data/profile/profile.md`. Be honest; a 60 is fine.
6. Write `data/shortlists/YYYY-MM-DD.md`:

```markdown
# Shortlist YYYY-MM-DD
| # | Score | Company (stage) | Role | Work mode / location | Salary | Apply via | Link |
|---|---|---|---|---|---|---|---|
| 1 | 84 | Acme (Series A, health AI) | Senior AI Engineer | EU remote | €110–130k | Ashby form | url |

## 1. Acme: Senior AI Engineer (84)
- Why it fits: … (map 3–5 requirements to concrete experience)
- Gaps / risks: …
- Work mode / location rules: …
```

7. Append rows scoring at least the **shortlist threshold** in `data/profile/profile.md` to
   `data/applications.csv` with status `shortlisted` (others with status `skipped`, a one-line
   reason in `notes`, so they're not re-found), one call per job:
   `python3 scripts/tracker.py add company="<Company>" role="<Role>" url=<url> source=<source> location_remote="<rules>" company_stage="<stage>" fit_score=<n> status=shortlisted notes="<one line>"`
   (it fills `id` and `date_found`, and refuses only a URL that is already in the tracker; if
   it warns about a row with the same company + role, check that it is not the same job).
   For every alert-email job added here
   (shortlisted or skipped), set its inbox row to `promoted`:
   `python3 scripts/alert_emails.py set <job_id> status=promoted`.
8. Last, after the shortlist is written, remember the candidates you judged so the next run
   drops the ones you passed over. For each candidate you actually judged (opened, or
   dismissed from the line itself as clearly off-profile), write one line containing just
   `{"url": "<url>"}` to `data/shortlists/YYYY-MM-DD_judged.jsonl` (do not copy the whole
   candidate line), then run
   `python3 scripts/tracker.py seen data/shortlists/YYYY-MM-DD_judged.jsonl`
   (appends their URLs to `data/seen.txt`; delete that file to see every job again).
   Candidates you did not get to stay out of it and show up again next run.
9. Report: the top 5 with score, one-line reason, and link. Then one line per source in
   `sources.md`: new / shortlisted / failed (e.g. `remotive: 14 new, 2 shortlisted`); also
   write these lines under `## Sources` at the end of `data/shortlists/YYYY-MM-DD.md`. A source
   that failed or found nothing on this run and in the previous shortlist's `## Sources` is
   named with a suggested replacement; change `sources.md` only when the user agrees.
