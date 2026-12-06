# Step 1b: LinkedIn job alerts → jobs found elsewhere

Runs before step 1. This step only finds each alert job off LinkedIn; step 1 scores,
shortlists and records the `resolved` ones (section 4).

LinkedIn alerts arrive by email. We read **only the email** and then find each job on
the company's own careers page or ATS. **Claude never opens, fetches, searches or browses
linkedin.com**: not the job links in the email, not "See all jobs", not with the browser.
The `linkedin_url` stored in the inbox is only for the user to click themselves.

Files: `data/linkedin/inbox.csv` (one row per LinkedIn job id), `data/linkedin/processed_messages.txt`
(Gmail message ids already ingested). Tool: `scripts/linkedin_alerts.py`.

## 1. Find new alert emails (Gmail connector)
Query: **unread** alerts only (sent directly, plus ones the user forwarded by hand).
Read = already processed (see "Mark as read" below), so they are never fetched again:
```
is:unread (from:jobalerts-noreply@linkedin.com OR "jobalerts-noreply@linkedin.com")
```
Second safety check, for an email that was processed but could not be marked read: for each
message run `python3 scripts/linkedin_alerts.py seen <message_id>`. If it prints `seen`,
skip it and mark it as read now.
If the user says they opened alerts in the connected Gmail account themselves (so they show as read
but were never processed), run once with `newer_than:7d` instead of `is:unread`.

## 2. Ingest each new email
Read the message with `get_thread` / `get_message` (plain text), then do one of:

- **A. Raw text (preferred when the body is available as a file),** e.g. a saved .txt/.eml:
  `python3 scripts/linkedin_alerts.py ingest <file> --message-id <id> --alert-date YYYY-MM-DD`
- **B. Extract yourself (normal path in a chat or scheduled run).** The email body is long
  because of tracking links, so don't copy it out. Write one compact line per job to
  `data/linkedin/incoming/<message_id>.jsonl`:
  ```json
  {"job_id": "1234567890", "title": "Senior Data Scientist", "company": "Acme", "location": "Austin, TX (Remote)", "easy_apply": false, "actively_recruiting": false}
  ```
  `job_id` = the number in `/jobs/view/<number>/` of that job's links. Then:
  `python3 scripts/linkedin_alerts.py ingest data/linkedin/incoming/<message_id>.jsonl --message-id <id> --alert-date YYYY-MM-DD --query "<alert keywords>"`

The script deduplicates by job id, records the message as processed, and pre-filters
following `data/profile/profile.md`:
- `not_remote` (no "Remote", and not in a city from `data/linkedin/local_cities.txt`) → `filtered`
- `local_onsite` (on-site/hybrid in one of those local cities) → `new`, check on-site days
- `us_only` (e.g. "United States (Remote)", "Columbus, OH (Remote)") → `new`: in scope as
  B2B contractor; the legal hard filters are checked on the real ad in section 3 below
- `eu_ok` / `unclear` → `new`
- already in `data/applications.csv` → `skipped`

Check the parsed list against the email once per run (count of jobs, companies).

What `ingest` does when something is off:
- **No jobs in the email** (not an alert, or a layout the parser doesn't know): it prints a
  WARNING, records the message as processed and exits 0, so the email isn't retried on every
  run. Mention that email in the report so the user can look at it.
- **Bad `.jsonl` lines** (not JSON, or no numeric `job_id`): it saves the valid lines, lists the
  bad ones, does **not** record the message, and exits 1. Fix or remove those lines and run the
  same `ingest` command again; jobs already saved are not duplicated.

**Mark as read:** once an alert email has been ingested and checked, mark it as read in
Gmail (remove the `UNREAD` label with the Gmail connector). Do this only after the
ingest succeeded; if it failed, leave the email unread so the next run picks it up.
Never archive, label-move or delete alert emails (leave the mailbox as it is).

## 3. Find each `new` job off LinkedIn
`python3 scripts/linkedin_alerts.py pending` lists them. For each one:
1. Web search, in this order, stopping when found:
   - `"<Company>" "<Title>" careers`
   - `"<Company>" "<Title>" site:jobs.ashbyhq.com OR site:boards.greenhouse.io OR site:jobs.lever.co OR site:apply.workable.com`
   - the company's careers page (search `"<Company>" careers`), then its job list
2. **Match carefully.** Companies often have several openings with the same title. Accept a
   posting only if the title, the location/remote rules and the posting date (recent) agree.
   If two or more candidates remain, keep them all in `notes` and set `status=ambiguous`;
   the user decides.
3. Read the real ad (WebFetch on the company/ATS page) and check the **hard filters** in
   `data/profile/profile.md` there: security clearance, citizenship / "US person", export control,
   government/defense work, "W-2 only / no contractors", on-site days, seniority. A plain
   "Remote US" or "must be based in <country>" is fine (B2B route); note it as
   `remote: <country> only (B2B)`.
4. Record the result:
   ```
   python3 scripts/linkedin_alerts.py set <job_id> external_url=<url> apply_channel=<ashby|greenhouse|lever|workable|company-site|email> status=resolved notes="<one line>"
   python3 scripts/linkedin_alerts.py set <job_id> status=filtered notes="<which hard filter, per the real ad>"
   python3 scripts/linkedin_alerts.py set <job_id> status=linkedin_only notes="not found off LinkedIn (Easy Apply?)"
   ```
   Easy Apply jobs are often **only** on LinkedIn. Mark them `linkedin_only`; the report
   gives the user the clean link to open themselves.

## 4. Hand over to step 1
Don't score or add anything to `data/applications.csv` here. Step 1
(`instructions/1_find_jobs.md`, "Alert emails" under "Sources") takes every `resolved` job, scores it with the rubric,
writes it to the shortlist and `data/applications.csv`, and then sets the inbox row to
`promoted`. From there on, step 2 (tailoring) uses only the external ad.

## 5. Report (part of the run summary)
```
LinkedIn alerts: N emails, M jobs (K new)
 • resolved → shortlisted: Company – Role – score – external link
 • linkedin_only (open yourself): Company – Role – https://www.linkedin.com/jobs/view/<id>/
 • filtered: X (US-only Y, not remote Z, clearance W)
```

## Tuning the alerts (tell the user when the alerts bring mostly misses)
- US + Remote alerts are fine (B2B route), but many US roles turn out to need clearance or
  citizenship. Keep at least one alert with location **European Union** + Remote as well.
- Use the target titles from `data/profile/profile.md`,
  not only "data scientist".
- If most jobs end as `linkedin_only` (Easy Apply), say so: those cost the user manual time.
