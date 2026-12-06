# Step 1: Find jobs

Goal: a short list of **remote** roles that fit `data/profile/profile.md`, scored and deduplicated.

## Sources (in this order)
0. **LinkedIn job alerts in Gmail**: run `instructions/1b_linkedin_alerts.md` first. It only
   finds each alert job off LinkedIn. Its `resolved` jobs
   (`python3 scripts/linkedin_alerts.py show resolved`) join the candidate list below, with
   `source=linkedin-alert`, `url=<external_url>` and the LinkedIn link in `notes`. This step
   scores, shortlists and records them like every other job (procedure steps 2–7).
1. **Remote job boards** (web search + WebFetch; the browser only if a page needs JavaScript,
   see "Reading postings" below):
   - https://remoteok.com (tags: ai, machine-learning, llm)
   - https://weworkremotely.com (Programming / Data categories)
   - https://wellfound.com/jobs (filter Remote + company stage; good for startups)
   - https://www.workingnomads.com, https://remotive.com, https://euremotejobs.com
   - https://jobs.ashbyhq.com, https://boards.greenhouse.io, https://jobs.lever.co: search
     `site:jobs.ashbyhq.com "remote" "AI engineer"` etc. to find companies; then list each
     company's open jobs with `scripts/ats_jobs.py` (below) instead of browsing its board.
2. **Hacker News "Ask HN: Who is hiring?"**: latest monthly thread, with the script (one call
   instead of reading hundreds of comments): `python3 scripts/hn_jobs.py`
   It prints every post in full (link, date, text, links in the post).
3. **Target companies** from the profile: if a company's jobs are on Greenhouse, Lever, Ashby or
   Workable, list them with the script; check the other careers pages directly:
   `python3 scripts/ats_jobs.py greenhouse:acme ashby:example-labs https://jobs.lever.co/example-co`
   (a board is `ats:slug` or the board's URL. It prints every open job with the board's own
   location, remote field and publish date. A board that fails is reported and the others
   still print.)

   **The scripts fetch; you judge.** `hn_jobs.py` and `ats_jobs.py` do not filter by title,
   age, remoteness or region. Their output is a candidate list: read it and judge each job against
   the profile (title fit, remote and region rules, hard filters) as you would a job board
   page, then open the posting itself for the ones that may fit (see "Reading postings").
4. **LinkedIn**: never accessed directly. Alerts come via Gmail (source 0). If the user pastes a
   LinkedIn link, take company + title from their message and find the posting elsewhere
   (`1b_linkedin_alerts.md`, section 3).

Search terms: use the role titles in `data/profile/profile.md` combined with "remote" and
"Europe", "EMEA", "worldwide", or "CET", and, if allowed, "remote US" / "United States" and
single European countries (e.g. "remote UK", "remote Germany", "remote Netherlands")
if `data/profile/profile.md` puts country-restricted remote roles in scope (B2B contracts).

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
1. Don't read `data/applications.csv` in full. Append the scripts' output (sources 2 and 3) to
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
| # | Score | Company (stage) | Role | Remote | Salary | Apply via | Link |
|---|---|---|---|---|---|---|---|
| 1 | 84 | Acme (Series A, health AI) | Senior AI Engineer | EU remote | €110–130k | Ashby form | url |

## 1. Acme: Senior AI Engineer (84)
- Why it fits: … (map 3–5 requirements to concrete experience)
- Gaps / risks: …
- Remote rules: …
```

7. Append rows scoring at least the **shortlist threshold** in `data/profile/profile.md` to
   `data/applications.csv` with status `shortlisted` (others with status `skipped`, a one-line
   reason in `notes`, so they're not re-found), one call per job:
   `python3 scripts/tracker.py add company="<Company>" role="<Role>" url=<url> source=<source> location_remote="<rules>" company_stage="<stage>" fit_score=<n> status=shortlisted notes="<one line>"`
   (it fills `id` and `date_found`, and refuses only a URL that is already in the tracker; if
   it warns about a row with the same company + role, check that it is not the same job).
   For every LinkedIn alert job added here
   (shortlisted or skipped), set its inbox row to `promoted`:
   `python3 scripts/linkedin_alerts.py set <job_id> status=promoted`.
8. Last, after the shortlist is written, remember the candidates you judged so the next run
   drops the ones you passed over. For each candidate you actually judged (opened, or
   dismissed from the line itself as clearly off-profile), write one line containing just
   `{"url": "<url>"}` to `data/shortlists/YYYY-MM-DD_judged.jsonl` (do not copy the whole
   candidate line), then run
   `python3 scripts/tracker.py seen data/shortlists/YYYY-MM-DD_judged.jsonl`
   (appends their URLs to `data/seen.txt`; delete that file to see every job again).
   Candidates you did not get to stay out of it and show up again next run.
9. Report: the top 5 with score, one-line reason, and link.
