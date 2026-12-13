# Step 1: Find jobs

Goal: a short list of jobs that fit the profile (`data/profile/profile.md`), scored and deduplicated.

## Sources
Read `data/profile/sources.md`: it lists where this user's jobs are and how to read each
source. Work through every row. Always:
- **Alert emails** (every `alert email:` row): step 1b reads them in its own helper or
  session, before this one. This step never searches or reads Gmail and does not open the 1b
  playbook. First run `python3 scripts/alert_emails.py ran-today`; if it does not print
  `ran today`, stop and say that 1b has not run today (a helper says it to the conversation
  that started it, which runs 1b first), unless you were told to go on without it this time
  (a scheduled run goes on and says so in the report). 1b only finds
  each alert job on the employer's site. Its `resolved` jobs
  (`python3 scripts/alert_emails.py show resolved`) join the candidate list below, with
  `source=<inbox source>-alert` (e.g. `linkedin-alert`), `url=<external_url>` and the board
  link, if any, in `notes`. This step scores, shortlists and records them like every other
  job (procedure steps 2–7); 1b opened their ads, so each gets a tracker row. One whose inbox
  notes start with `hard filter:` is `skipped`, its `reasoning` naming that filter. Its
  `board_only` jobs are recorded too ("Board-only jobs").
- **LinkedIn**: never accessed directly. If the user pastes a LinkedIn link, take company +
  title from their message and find the posting on the company's careers page or ATS board
  (web search `"<Company>" "<Title>" careers`); never open the LinkedIn link.
- **Scripts** named in `sources.md`: `scripts/ats_jobs.py` lists a company's open jobs from
  its Greenhouse, Lever, Ashby or Workable board
  (`python3 scripts/ats_jobs.py greenhouse:acme ashby:example-labs https://jobs.lever.co/example-co`;
  a board that fails is reported and the others still print); `scripts/hn_jobs.py` prints
  every post of the latest Hacker News "Who is hiring?" thread in full.

  **The scripts fetch; you judge.** `hn_jobs.py` and `ats_jobs.py` do not filter by title,
  age, work mode or location. Their output is a candidate list: read it and judge each job
  against the profile (title fit, work mode and location rules, hard filters) as you would a
  job board page, then open the posting itself for the ones that may fit (see "Reading postings").
  A long list goes through triage first (below).

Search terms: build them from the profile's target titles, work mode and location (and the
languages the ads may be written in). Include country-restricted remote roles only if
`data/profile/profile.md` puts them in scope.

### Triage of long lists (a helper on the `reader` model)
For `hn_jobs.py` output, `ats_jobs.py` feeds and any list over about 40 lines, give the list to
a subagent on the profile's `reader` model (in Claude Code, the Agent tool with `model` set to
it; "Models" in `data/profile/profile.md`). Give it
a short summary of the profile's rules (target titles, work mode and the on-site/hybrid it
allows, regions, salary floor) and this job: drop a line only on an explicit rule, namely
on-site or hybrid stated outside what the profile allows; an intern or junior title, or
another level or kind of role the profile rules out (e.g. pure data-analyst or BI roles for
an engineer); a title clearly unrelated to the target titles; a stated pay maximum below the
profile's floor.
Anything uncertain is kept. That includes a hybrid or on-site line naming a country or region
that contains a city the profile allows (e.g. "France" when some days in Paris are allowed),
with the office days not stated. It appends every dropped line, with a `"drop_reason"` field, to
`data/shortlists/YYYY-MM-DD_dropped.jsonl` and replies with only the kept lines plus the drop
counts by reason. You judge the kept lines (procedure step 2); the report gives the counts.
Without subagents (e.g. Claude Desktop), apply the same rules yourself.

### Sources not set up yet
When `data/profile/sources.md` is missing or has no rows beyond the three standard ones, and
has no `Extra sources: declined` line, the sources must be set up with the user first
(`instructions/0_setup.md`, section 5). A helper stops and says so to the conversation that
started it; a session that talks to the user does that section itself, then searches.

## Target companies
Listed in `data/profile/profile.md` ("Target companies"); check each careers page every run
(through `scripts/ats_jobs.py` when the profile names the company's ATS board).

## Reading postings (keep each read small)
Every page you read stays in the conversation and is re-sent on every later turn, so read
postings as text, ask only for what you need, and open a posting only when its list line
says it may fit (procedure step 2):
- **Opening postings is reading work**: give it to a subagent on the `reader` model (a few
  postings each) that returns only the fields below, and judge them here. Without subagents
  (e.g. Claude Desktop), read them yourself as below.
- **One field list, for every posting**, in the order of the tracker's columns; give it to the
  helper as it is:
  1. `company`
  2. `role`: the title as written
  3. `url`
  4. `date_posted`: YYYY-MM-DD, or empty if the ad gives no date
  5. `location_remote`: where and how the work is done (remote / hybrid / on-site, region,
     time zone), and quote the sentence
  6. `eligibility`: contract type and legal limits (B2B or contractors ok, employees only /
     W-2, work authorisation, visa sponsorship, citizenship, clearance, export control), and
     quote each such sentence; "not stated" if there is none
  7. `salary`: as the ad states it, or "not stated"
  8. `requirements`: must-haves, then key nice-to-haves, as short phrases separated by `;`
     (at most 400 characters)
  9. `summary`: 2-3 sentences on what the job is (at most 400 characters; never the ad text)
  10. how to apply: email address, ATS link or form
  11. closing date, only if the ad gives one
- **WebFetch first**, with a precise question instead of "summarise this page": "Return:" and
  the field list above.
- **Ashby** job pages (`jobs.ashbyhq.com`) need JavaScript, so WebFetch gets no ad text. Use
  the board's public JSON instead: `scripts/ats_jobs.py ashby:<slug>` lists its jobs, and
  WebFetch on `https://api.ashbyhq.com/posting-api/job-board/<slug>` with a question about one
  job (by title or URL) returns that job's `descriptionPlain`. If that reply has no text for
  the job, read the Ashby job page in the browser as below.
- **Browser only when WebFetch gets no ad text** (JavaScript-only pages), and **never in this
  session**: loading the browser tools makes Claude Code send the whole conversation again at
  the full price. Give such pages to a `reader` helper that loads the browser tools itself
  (Claude in Chrome: `tabs_create_mcp`, `navigate`, `get_page_text`, in one `ToolSearch`
  call), reads each page with `get_page_text` (never screenshots) and returns only the fields
  above. Without subagents, read it in the browser yourself.

## Posting age
A judgment, not a fixed cut-off. A job still listed on the employer's own careers page or ATS
board is open, whatever its date. On boards that copy postings from elsewhere, and on Hacker
News, skip a posting older than about 30 days (or the number in the profile's "Pipeline
settings", if it gives one) unless the employer still lists the job.

## Board-only jobs (alert jobs found only on the job board)
The tracker is the one list of them, status `board_only`. On every search, also one without
1b, record each inbox row that is still `board_only` (older ones included):
`python3 scripts/alert_emails.py pending --board-only`
Judge each **only from what the alert email says** (title, company, location): no search, no
company check, and never open, fetch or browse the board (linkedin.com, wellfound.com, ...).
Write the `reasoning` first (format in procedure step 6, at most 400 characters),
then a rough score with the profile's rubric, and record every one, whatever the score:
`python3 scripts/alert_emails.py record <job_id> reasoning='Fit: …; Gaps: unknown, alert line only; Work mode: … -> open on the board' fit_score=<n>`
It adds the tracker row (`url` = the inbox's own `board_url`, else "in the <Board> alert of
<date>"; never a link from an email) and marks the inbox row `promoted`, so a job is recorded
once. A job the tracker already has is not added; it says which row.

**When the candidate pastes the ad's text** of a `board_only` row (find it with
`python3 scripts/tracker.py show --company "<Company>"`), score it as usual from that text:
hard filters, procedure steps 4 and 5, then fill that row instead of adding one:
`python3 scripts/tracker.py set <id> eligibility='…' salary='…' requirements='…' summary='…' reasoning='…' fit_score=<n> status=<shortlisted|skipped>`
(plus `location_remote`, `date_posted` and `company_stage` where known; a hard filter makes
it `skipped`, as in procedure step 3, with an empty `fit_score=` to clear the rough score).
A shortlisted one goes into today's shortlist. A job the candidate says is gone:
`status=closed`.

## Procedure
1. Don't read `data/applications.csv` in full. Append the scripts' output (`ats_jobs.py`, `hn_jobs.py`) to
   `data/shortlists/YYYY-MM-DD_candidates.jsonl` (`>>`) and drop the jobs seen before:
   `python3 scripts/tracker.py dedupe data/shortlists/YYYY-MM-DD_candidates.jsonl`
   It drops a job whose URL is already in the tracker or in `data/seen.txt` (the URLs of
   candidates judged in earlier runs, step 8), and a **duplicate**: same company + exact role
   (case and punctuation ignored) as a tracker row found in the last 183 days. Each duplicate
   is printed on stderr with that row (`same as tracker #12 (shortlisted, 2026-03-01)`); list
   them in the report. Exception: when that row is `skipped` and the new job's location differs
   from the row's, the job is kept with a `"known"` note, as is a match with an older row, e.g.
   `"known": "id 12 skipped: US only"`: judge whether it is the same job or one worth a new
   row. HN lines carry no company or role, so dedupe cannot match them by name: for each HN
   post you consider, and for a job found by hand, run
   `python3 scripts/tracker.py dedupe --url "<url>" --company "<Company>" --role "<Role>" --location "<location>"`
   with company, role and location taken from the post's first line (exit 1 if its URL is
   already known or it is a duplicate; exit 0 otherwise, naming any other row with the same
   company + role). That is how a monthly HN repost (new item id) is recognised.
   A job matching a `board_only` row is never dropped as a duplicate: dedupe keeps it with
   `"known": "board_only #N: ..."` (`tracker.py dedupe --url` prints `new; same company + role
   as board_only #N ...`). It is that row's employer posting: open and judge it, and fill
   row #N with `tracker.py set` instead of adding a new row (`url=<posting>`, the board link
   into `notes`, the fields of step 6, `status=shortlisted` or `skipped`; where step 6 leaves
   `fit_score` out, pass it empty, `fit_score=`, to clear the rough score).
2. **Judge on the list line first.** Triage a long deduplicated list first ("Triage of long
   lists"). Collect 20–40 new candidate postings and judge each from
   its line in the script output or board list (title, company, location / work
   mode, date): drop it there when the title is off-profile, the location or work mode hits a
   hard filter, or it is too old (see "Posting age"). Open the posting itself only for the
   ones that may fit, and extract the field list in "Reading postings". When the line leaves
   it open, open the posting: never drop a job on a guess. A `resolved` alert job is never
   dropped here: its ad was already opened in 1b.
3. Drop duplicates (they have their row already). **Every job whose posting was opened gets a
   tracker row** (step 6), also when the ad shows it hits a **hard filter** or is too old (see
   "Posting age"): that one is `skipped`, its `reasoning` names the filter or the age, and it
   needs no score. Only a job thrown out on its list line alone (step 2) stays out of the
   tracker; its URL goes to `data/seen.txt` (step 8).
   When remote eligibility is unclear (e.g. "Remote" with no region), keep it, but mark it `remote: unclear`.
   Remote limited to the US or to one European country, if the profile allows it: keep it and mark it
   `remote: <country> only (B2B)`, unless it hits a legal-reason hard filter (citizenship,
   clearance, export control, "no contractors / W-2 only", etc.). Score it like any other remote role.
4. Score each job that is left with the rubric in `data/profile/profile.md`, reasoning first:
   write the job's
   `reasoning` (format in step 6), then give the score that follows from it, never a score
   justified afterwards. Be honest; a 60 is fine. Deduct
   for employment type (employees only, no contractors, W-2) only when the ad states it,
   never on a guess from the company or the country.
5. Quick company check (1–2 searches), only for jobs at or above the shortlist threshold: stage /
   funding, size, domain, anything alarming (layoffs, shutdown). If it changes the picture,
   revise `reasoning` first (still at most 400 characters), then the score and decision that
   follow from it. Step 2 researches the company in full anyway.
6. Add every job whose posting was opened to `data/applications.csv` first, so its tracker `id`
   exists: status `shortlisted` at or above the **shortlist threshold** in
   `data/profile/profile.md`, else `skipped` (so it is not re-found), as is every one that hits
   a hard filter or is too old (step 3; leave `fit_score` out), one call per job:
   `python3 scripts/tracker.py add company='<Company>' role='<Role>' url='<url>' source=<source> date_posted=<YYYY-MM-DD> location_remote='<where and how>' eligibility='<terms>' salary='<salary>' company_stage='<stage>' requirements='<a; b; c>' summary='<2-3 sentences>' reasoning='Fit: …; Gaps: …; Work mode: … -> <decision>' fit_score=<n> status=<shortlisted|skipped>`
   - `reasoning`, on every row, shortlisted and skipped (at most 400 characters in all):
     write it first; `fit_score` and the decision follow from it. `Fit:` why the job fits
     and is worth applying to, `Gaps:`, `Work mode:`, then `->` the decision, e.g.
     `Fit: Python and ML match; Gaps: no dbt; Work mode: remote EU -> apply` or
     `Fit: title only; Gaps: deep SQL; Work mode: on-site -> skip`.
   - `requirements`, `salary` and `eligibility` are required too; write "not stated" where
     the ad says nothing. A job dropped on its list line alone is not added (step 3); only
     when the user asks to record a job nobody opened, use
     `tracker.py add --list-line … status=skipped`, which needs only `reasoning`.
   - Single-quote the values, so `$` and backticks from an ad stay literal (an apostrophe
     inside is written `'\''`).
   - `notes` is for anything else (e.g. the board link), not the skip reason. A closing date
     goes in `next_action='apply by YYYY-MM-DD'`.

   It prints the new `id`, fills `date_found`, and refuses a URL that is already in the
   tracker or a value it does not accept (the message says which; fix it and run it again). If
   it warns about a row with the same company + role, check that it is not the same job. For
   every alert-email job added here (shortlisted or skipped), set its inbox row to
   `promoted`: `python3 scripts/alert_emails.py set <job_id> status=promoted`.
   Then record the board-only alert jobs ("Board-only jobs").
7. Write `data/shortlists/YYYY-MM-DD.md`: the shortlisted jobs, then the board-only jobs
   recorded in this run, best score first (leave that section out when there are none; all
   open ones: `python3 scripts/tracker.py show --status board_only`). The `#` is the tracker
   `id`, so "prepare documents for #12" means the same job on every day. Scheduled runs never prepare a job
   from the board-only section:

```markdown
# Shortlist YYYY-MM-DD
| # | Score | Company (stage) | Role | Work mode / location | Salary | Apply via | Link |
|---|---|---|---|---|---|---|---|
| 12 | 84 | Acme (Series A, health AI) | Senior AI Engineer | EU remote | €110–130k | Ashby form | url |

## #12 Acme: Senior AI Engineer (84)
- Why it fits: … (map 3–5 requirements to concrete experience)
- Gaps / risks: …
- Work mode / location rules: …

## Open on the board yourself
Scored from the alert email only. Paste an ad's text to have it scored in full.

| # | Score | Company | Role | Location | Link / alert | Why |
|---|---|---|---|---|---|---|
| 14 | 70 | Example Labs | ML Engineer | Remote, EU | in the Wellfound alert of YYYY-MM-DD | title matches; stack unknown |
```

8. Last, after the shortlist is written, remember the candidates you judged so the next run
   drops the ones you passed over. For each candidate you actually judged (opened, or
   dismissed from the line itself as clearly off-profile), write one line containing just
   `{"url": "<url>"}` to `data/shortlists/YYYY-MM-DD_judged.jsonl` (do not copy the whole
   candidate line), then run
   `python3 scripts/tracker.py seen data/shortlists/YYYY-MM-DD_judged.jsonl`
   and, if triage dropped any,
   `python3 scripts/tracker.py seen data/shortlists/YYYY-MM-DD_dropped.jsonl`
   (appends their URLs to `data/seen.txt`; delete that file to see every job again).
   Candidates you did not get to stay out of it and show up again next run.
9. Report: the top 5 with tracker `#`, score, one-line reason, and link; the board-only jobs
   recorded (how many, and the best ones, to open on the board); the duplicates dedupe dropped,
   each with the earlier tracker row; the triage drop counts by reason. Then one line per source in
   `sources.md`: new / shortlisted / failed (e.g. `remotive: 14 new, 2 shortlisted`); also
   write these lines under `## Sources` at the end of `data/shortlists/YYYY-MM-DD.md`. A source
   that failed or found nothing on this run and in the previous shortlist's `## Sources` is
   named with a suggested replacement; change `sources.md` only when the user agrees.
10. After the report, ask the user: "Do you want the results page?" A helper does not ask: the
    conversation that started it does, after every search. A scheduled run skips this step. On
    yes, run `python3 scripts/results_page.py` (with `--date YYYY-MM-DD` if the search's rows are
    from an earlier day). It makes the page from that day's rows of `data/applications.csv` and
    opens it in the user's browser; if it says it could not, give the user the file path. For
    the page, never open an ad and never search or score again. On the page the user picks jobs,
    writes feedback and copies a message ("Prepare documents for #12, #15. Feedback: …") to
    paste here.
