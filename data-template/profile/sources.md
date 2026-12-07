# Job sources

> Where step 1 looks for jobs (`instructions/1_find_jobs.md`). Free text: one row per source.
> If the table below has only the three standard rows, Claude asks about your field, location
> and work mode on the first search run, proposes sources, tries each once and fills the
> table in with you. If you keep only the standard rows, Claude adds the line
> `Extra sources: declined` and stops asking; delete that line to run the setup again.
> Edit it any time: add, remove or reword rows.
> Large general boards (Indeed, StepStone, Glassdoor, LinkedIn) refuse automated reading: use
> their saved-search **alert emails**, sent to the Gmail account connected to Claude.

| Source | How Claude reads it | Notes |
|---|---|---|
| LinkedIn alerts | alert email: `from:jobalerts-noreply@linkedin.com` (step 1b) | never open linkedin.com |
| Web search | queries built from the target titles, work mode and location in `profile.md` | |
| Target companies | `scripts/ats_jobs.py <board>` when `profile.md` names the board; otherwise the careers page | listed in `profile.md` |

<!-- Row shapes you can add (copy, then edit):
| <board> alerts | alert email: `from:<sender>` (step 1b) | you set up the saved search; forward it to the connected Gmail |
| Wellfound alerts | alert email: `from:team@hi.wellfound.com` (step 1b) | startups; saved searches on wellfound.com |
| <board or feed name> | WebFetch <URL>; the browser if the page needs JavaScript; or a command | search terms, filters, what worked last time |
| Hacker News "Who is hiring?" | `python3 scripts/hn_jobs.py` | tech roles only |
-->

<!-- Example set 1: "remote tech roles, EU-based" (the list step 1 used before sources moved here).
1. **Remote job boards** (web search + WebFetch; the browser only if a page needs JavaScript,
   see "Reading postings" below):
   - https://remoteok.com (tags: ai, machine-learning, llm)
   - https://weworkremotely.com (Programming / Data categories)
   - Wellfound: alert emails only (`from:team@hi.wellfound.com`, step 1b); saved searches
     Remote + company stage; good for startups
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

As table rows:
| remoteok | WebFetch https://remoteok.com (tags: ai, machine-learning, llm) | |
| We Work Remotely | WebFetch https://weworkremotely.com (Programming / Data categories) | |
| Wellfound alerts | alert email: `from:team@hi.wellfound.com` (step 1b) | saved searches: Remote + company stage; good for startups |
| Working Nomads, Remotive, EU Remote Jobs | WebFetch https://www.workingnomads.com, https://remotive.com, https://euremotejobs.com | |
| Ashby, Greenhouse, Lever boards | web search `site:jobs.ashbyhq.com "remote" "AI engineer"` etc. (also boards.greenhouse.io, jobs.lever.co) to find companies; then `scripts/ats_jobs.py` per company | |
| Hacker News "Who is hiring?" | `python3 scripts/hn_jobs.py` (latest monthly thread, every post in full) | tech roles only |
-->

<!-- Example set 2: "on-site, any field" (e.g. an HR role in Berlin).
| <national general board, e.g. StepStone> alerts | alert email: `from:<the board's alert sender>` | saved search: your titles + city + radius |
| <second national board> alerts | alert email: `from:<sender>` | same search |
| Public employment service job board | WebFetch its search page with your titles + city, if it answers; else its alert emails | |
| Employers' careers pages | the target companies in `profile.md`: WebFetch each careers page | large local employers in your field |
| Web search | `"<title>" <city>` and `"<title>" <city> <language of the ads>` | |
-->

## Alert senders
Notes for step 1b, one section per board whose alert emails you get: the `--source` name,
what one email holds, whether it shows a job id, how it writes locations, anything to watch
for. Claude adds a section, written from a real email without personal details, when a new
board's alerts are added. Delete the sections for boards you don't use.

### LinkedIn (`--source linkedin`)
- Sender: `jobalerts-noreply@linkedin.com`. One email per saved search, a few jobs each.
- `job_id` = the number in `/jobs/view/<number>/` of that job's links (read it; never open the
  link). The script builds the clean `https://www.linkedin.com/jobs/view/<id>/` as `board_url`,
  only for you to click.
- Each job line has title, company, location and sometimes "Easy Apply" (`easy_apply: true`).
- In an alert for remote jobs, a location line with only a city or country (e.g. "London")
  is often the company's office, not a work-mode rule: leave the job `new`; the ad decides.
- Easy Apply jobs are often only on LinkedIn: `board_only`.

### Wellfound (`--source wellfound`)
- Sender: `team@hi.wellfound.com`. Subject `New job: <title> at <company>, and N more matches -
  Wellfound`. The subject names one job, but the body lists **all N + 1**.
- The body groups jobs under "Your job alerts for: <keywords>", one group per saved alert; put
  those keywords in each line's `query`. The same job can appear under two alerts, or again
  in a later email: the script keeps each repeat with a "same job?" note naming the earlier
  row; settle it from the note.
- Per job: the title, then `<Company> / <size> Employees`, then
  `<salary> • <equity> | <locations> | <years> of exp` (salary and equity are often missing),
  then badges ("Actively Hiring", "Promoted", stage), sometimes an "Our take" paragraph.
  Take the location from the part between the `|` signs; "Remote" appears there or in the title.
- **A location without "Remote" (in it or in the title) is on-site** on Wellfound: filter it
  on the list line against the profile's regions and work mode, with no lookup. The reader
  gives such a line a `drop_reason` (e.g. "Wellfound on-site: Bengaluru") when that place is
  outside the profile's regions.
- **No job ids**: every link is a `links.wellfound.com` tracking redirect. Leave `job_id` out
  and never open or copy those links.
- Many early-stage companies post only on Wellfound: `board_only`, reported as "in the
  Wellfound alert of <date>".
