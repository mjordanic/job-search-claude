# Step 1b: job-alert emails → jobs found on the employer's site

Runs before step 1, in its own helper on the profile's `search` model (Claude Code) or its own
session (without helpers): never in the same context as step 1. Every turn re-reads the whole
conversation, so email text left here would be paid for again on every step-1 turn; step 1
reads only what this step leaves in `data/alerts/`. This
step only finds each alert job on the employer's own careers page or applicant-tracking board
(ATS); step 1 scores, shortlists and records the `resolved` ones, and records the
`board_only` ones from the email alone (section 4).

Large boards (LinkedIn, Indeed, StepStone, Glassdoor, Wellfound, ...) refuse automated
reading, but they all send saved-search alert emails. We read **only the email**, then find
each job off the board. The senders are the `alert email: from:<sender>` rows of
`data/profile/sources.md`; each board's specifics are its notes under "Alert senders" in the
same file (section 6).

- **Claude never opens, fetches, searches or browses linkedin.com** (not the job links in
  the email, not "See all jobs", not with the browser). Other boards' links in alert emails
  are tracking redirects: never open or copy them either. Work from company + title.
- **Plain URLs only.** `external_url` is the employer's or ATS page you found yourself, never a
  link copied out of an email.

Files: `data/alerts/inbox.csv` (one row per job), `data/alerts/processed_messages.txt` (Gmail
message ids already ingested), `data/alerts/last_run.txt` (date of the last 1b run). Tool:
`scripts/alert_emails.py`. (An older `data/linkedin/` inbox is moved there and upgraded the
first time the script runs.)

## 1. Find new alert emails (Gmail connector)
One query for every sender in `sources.md`: **unread** alerts only (sent directly or forwarded
by a Gmail filter, plus ones the user forwarded by hand, which carry the sender in the body).
Read = already processed (see "Mark as read" below), so they are never fetched again:
```
is:unread (from:<sender 1> OR "<sender 1>" OR from:<sender 2> OR "<sender 2>")
```
Second safety check, for an email that was processed but could not be marked read: for each
message run `python3 scripts/alert_emails.py seen <message_id>`. If it prints `seen`,
skip it and mark it as read now.
If the user says they opened alerts in the connected Gmail account themselves (so they show as read
but were never processed), run once with `newer_than:7d` instead of `is:unread`.

## 2. Ingest each new email
**Read each email in a subagent, not in this conversation.** An alert body is 85–90% tracking
links (4–15k tokens per email), and whatever this conversation reads it re-reads on every later
turn. This session runs on the `search` model (it judges and checks hard filters); give one
or two emails to each subagent on the profile's `reader` model (in Claude Code, the Agent tool
with `model` set to it; more emails per subagent make its own context long and dear), with a short summary
of the profile's rules (target titles, work mode, regions) and this job: read message
`<message_id>` with `get_message` (plain text), write one compact line per job to
`data/alerts/incoming/<message_id>.jsonl`, following only the line format below and the
sender's notes (section 6), add a `drop_reason` to a line that clearly breaks one of those
rules (as the line states it, e.g. "on-site Berlin", "internship"), and reply with only the
number of jobs written and any line it was unsure of. The subagent never opens a link from the
email and does not run `ingest`, judge duplicates or set any status; this session does those. Then check the file's count against the email's subject or the subagent's reply. Where
subagents are not available (e.g. Claude Desktop), read the email yourself, write the lines,
and do not quote the body in your replies.

Each line, in `data/alerts/incoming/<message_id>.jsonl`:
```json
{"job_id": "1234567890", "title": "Senior Data Scientist", "company": "Acme", "location": "Austin, TX (Remote)", "easy_apply": false, "query": "data scientist"}
```
- `job_id`: the board's own job id, only where the sender's notes say the email shows one. Otherwise
  leave it out; the script keys the job by company + title.
- `location`: everything the email says about place and work mode, as written.
- `easy_apply` and `query` are optional. Give `query` per line when one email groups jobs
  under several alerts; else pass `--query` once.
- `drop_reason` (optional): the reader's suggestion that the job clearly does not fit. `ingest`
  puts it in the notes (`reader suggests filtered: …`) and leaves the job `new`; this session
  confirms it with `status=filtered` or keeps the job.

Then:
`python3 scripts/alert_emails.py ingest data/alerts/incoming/<message_id>.jsonl --source <sender name> --message-id <id> --alert-date YYYY-MM-DD --query "<alert keywords>"`
(`<sender name>` is the `--source` name in the sender's notes, e.g. `linkedin`, or the
board's name in lower case.)

The script does not add a job whose board `job_id` is already in the inbox, and records the
message as processed. A job whose company + title (case and punctuation ignored) match a row
of `data/applications.csv` found in the last 183 days is a **duplicate**: it is saved as
`skipped` with `notes="same as tracker #N (<status>, <date_found>)"`; list those in the
report. Exception: when that row is `skipped` and the job's location differs from the row's,
the job stays `new` with a "same job?" note naming the row, as does a match with an older row
and a match with a `board_only` row (note `board_only #N ...`: look the job up on the employer's
site as for any `new` job; if you find it, step 1 fills row #N, if not, set it `board_only` again
and `record` skips it as a repeat);
**you** decide whether it is the same job (then `status=skipped notes="same as tracker #N"`)
or another opening. Every other job is `new`. A job without a `job_id` whose company + title match an earlier inbox row
(from an earlier email, or listed twice in this one) is also kept, under its own key
(`…-2`, `…-3`), with a note such as `same company + title as inbox row wellfound:acme-ml-engineer
(filtered, Berlin): same job?`. Judge it from that note: if it is the same job, set it like
the earlier row (`status=skipped notes="same as <row>"`, or `status=filtered` with the earlier
row's reason) without opening the posting again; only when the note leaves it open (e.g. a
new location or work mode) treat it as a new job. **You** also read each job's location and title against
`data/profile/profile.md` (work mode, regions, hard filters), confirm or reject each reader
`drop_reason`, and set `filtered` with the reason for every job that clearly does not fit:
`python3 scripts/alert_emails.py set <job_id> status=filtered notes="<reason>"`
(`<job_id>` as `pending` prints it, e.g. `wellfound:acme-ml-engineer`).
When the location line is not enough to decide, leave the job `new`; section 3 checks the real ad.
Boards write locations differently (a city alone can be an office or an on-site rule): follow
the sender's notes.

Check the ingested count against the email's subject or the subagent's reply once per run;
do not open the email body for this (unless you read the email yourself because subagents
are not available).

What `ingest` does when something is off:
- **No jobs in the email** (not an alert, or no job lines): it prints a WARNING, records the
  message as processed and exits 0, so the email isn't retried on every run. Mention that email
  in the report so the user can look at it.
- **Bad `.jsonl` lines** (not JSON, a `job_id` with spaces, or neither `job_id` nor company +
  title): it saves the valid lines, lists the bad ones, does **not** record the message, and
  exits 1. Fix or remove those lines and run the same `ingest` command again; jobs already
  saved are not duplicated.

**Mark as read:** once an alert email has been ingested and checked, mark it as read in
Gmail (remove the `UNREAD` label with the Gmail connector). Do this only after the
ingest succeeded; if it failed, leave the email unread so the next run picks it up.
Never archive, label-move or delete alert emails (leave the mailbox as it is).

## 3. Find each `new` job on the employer's site
Only after section 2 is done for every email: the duplicates are `skipped` and every job the
list line already rules out (title, level, location, work mode, hard filters) is `filtered`,
so no lookup is spent on them. `python3 scripts/alert_emails.py pending` lists the jobs still
`new`. The lookups (steps 1–3 below) are reading work: give them to subagents on the profile's
`reader` model, a few jobs each, that return for each job the URL found (or none, or the several
candidates) and the ad's location rules, apply channel and any sentence about the hard filters
below, quoted. Give each helper these reading rules too: an Ashby ad is read from
`https://api.ashbyhq.com/posting-api/job-board/<slug>` (WebFetch, asking about the one job), as
the ad page itself needs JavaScript (if that reply has no text for the job, the helper says so
and this session gives the page to a browser reader, as `instructions/1_find_jobs.md`
"Reading postings" describes; this session never loads the browser tools); and
`python3 scripts/ats_jobs.py <ats>:<slug>` (e.g. `ashby:acme`, `greenhouse:acme`) lists a
found board's open jobs, which settles a match faster than searching (or run it yourself for
a slug a helper found). This session decides and
records (step 4). Without subagents, do it yourself. For each job:
1. Web search, in this order, stopping when found:
   - `"<Company>" "<Title>" careers`
   - `"<Company>" "<Title>" site:jobs.ashbyhq.com OR site:boards.greenhouse.io OR site:jobs.lever.co OR site:apply.workable.com`
   - the company's careers page (search `"<Company>" careers`), then its job list
2. **Match carefully.** Companies often have several openings with the same title. Accept a
   posting only if the title, the location/remote rules and the posting date (recent) agree.
   If two or more candidates remain, keep them all in `notes` and set `status=ambiguous`;
   the user decides.
3. Read the real ad (WebFetch on the company/ATS page; for Ashby see
   `instructions/1_find_jobs.md`, "Reading postings") and check the **hard filters** in
   `data/profile/profile.md` there: security clearance, citizenship / "US person", export control,
   government/defense work, "W-2 only / no contractors", on-site days, seniority. A plain
   "Remote US" or "must be based in <country>" is fine (B2B route); note it as
   `remote: <country> only (B2B)`.
4. Record the result:
   ```
   python3 scripts/alert_emails.py set <job_id> external_url="<url>" apply_channel=<ashby|greenhouse|lever|workable|company-site|email> status=resolved notes="<one line>"
   python3 scripts/alert_emails.py set <job_id> status=board_only notes="not found off <board>"
   ```
   A job whose real ad hits a hard filter is `resolved` too, with
   `notes="hard filter: <which one, per the real ad>"`: its ad was opened, so step 1 records it
   in the tracker as `skipped`. `filtered` is only for jobs ruled out without opening an ad.
   Jobs that are only on the board (LinkedIn Easy Apply, many Wellfound startups) are
   `board_only`; step 1 adds them to the tracker and the shortlist, for the user to open
   themselves.

## 4. Hand over to step 1
Don't score or add anything to `data/applications.csv` here. Step 1
(`instructions/1_find_jobs.md`, "Alert emails" under "Sources") takes every `resolved` job,
records it in `data/applications.csv` and then sets the inbox row to `promoted`. From there on,
step 2 (tailoring) uses only the external ad. Step 1 also records every `board_only` job, with
a rough score from the alert email alone ("Board-only jobs" there).
At the end of every run, also one that found no new emails, run
`python3 scripts/alert_emails.py mark-run`: step 1 checks it to know 1b ran today.

## 5. Report (part of the run summary)
```
Alert emails: N emails (per sender), M jobs (K new)
 • duplicates (skipped by ingest): Company – Role – same as tracker #N (status, date)
 • resolved: Company – Role – external link (and the hard filter, if the real ad hit one)
 • board_only (open yourself): Company – Role – board link, or "in the <board> alert of <date>"
 • filtered: X (with the reasons, e.g. region Y, not remote Z, clearance W)
```

## 6. Senders
Each board's notes are under "Alert senders" in `data/profile/sources.md` (what one email
holds, whether it shows a job id, how it writes locations); give the reader helper that
sender's notes. A sender with no notes there: use its section under "Alert senders" in
`data-template/profile/sources.md`, if it has one, and offer in the report to copy it into the
user's file (an unattended run uses it, says so in the report and does not edit the user's
file). A sender with no notes in either file: the reader works from the line format alone and
says what it was unsure of; at the end, propose a note for it, written from that email without
personal details, and add it to `sources.md` when the user agrees.

## Tuning the alerts (tell the user when the alerts bring mostly misses)
- Create alerts for your titles, location and work mode (the target roles, regions and work
  mode in `data/profile/profile.md`). If a region is only partly in scope (for example
  country-restricted remote roles), keep a separate alert for it, so a miss shows which alert
  is off.
- Use all the target titles from `data/profile/profile.md`, not only the most obvious one.
- If most jobs of one board end as `board_only`, say so: those cost the user manual time.
