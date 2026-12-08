# Candidate profile: Your Name

> Fill in everything marked **TODO**. Claude reads this file before every step: it decides
> what to search for, what to skip, how to score, and what may be claimed about you.
> If a TODO blocks a decision, Claude asks instead of guessing.

## Identity & contact
- Name: **TODO** (ASCII fallback for forms, if your name has accents: **TODO**)
- Email (used on the CV and in applications): **TODO**
- Website / portfolio: **TODO** (optional: delete the line if you have none)
- LinkedIn: **TODO**
- Other links (optional, e.g. GitHub; delete the line if none): **TODO**
- Location: **TODO** city, country (time zone)
- Citizenship / work authorisation: **TODO** (e.g. "EU citizen, can work anywhere in the EU")
- Languages: **TODO** (e.g. "English C2, German B1. No French: roles that require French are a skip.")

## What I'm looking for
- **Work mode: TODO** (on-site / hybrid / remote, and where. E.g. "on-site or hybrid in Berlin,
  up to 40 km commute", or "fully remote, within EU/EMEA or worldwide. Occasional travel OK.")
  On-site allowance, if any: **TODO** (e.g. "up to 1 day/week on site in Berlin"). Anything more
  on site, or on site elsewhere, counts as "not remote".
- **Country-restricted remote (only if you work remotely; else delete): TODO** decide: apply to "Remote, US only" / "UK only" roles as a
  B2B contractor (through your own company or an EOR/contractor platform such as Deel)? If yes,
  say through which company, and these roles are scored like any other remote role.
- Remote roles open only to a list of countries that leaves yours out: **TODO** (apply as a
  contractor and say so / ask me first / skip).
- **Working hours / overlap: TODO** (e.g. "until 18:00 CET; ~1 h overlap with US Eastern").
  Claude never promises more than this.
- Engagement: **TODO** (employee in which countries / contractor / B2B / freelance)
- Seniority: **TODO** (e.g. Junior / Senior / Lead / Head of)
- Salary **ask: TODO** (per region or currency if it differs, e.g. "EUR 65k in Germany").
  **Floor** (lowest acceptable, never disclosed): **TODO**. Jobs whose stated maximum is below
  the floor fail the compensation check in scoring.
- Company type / stage / size: **TODO** (e.g. "mid-size employers, public sector OK; lower priority: agencies")
- Notice period / start date: **TODO**

## Target role titles (search terms)
Primary:
- **TODO** (e.g. HR Business Partner, People Partner; or Machine Learning Engineer, Applied Scientist)

Secondary:
- **TODO**

## Strongest themes (match against job ads)
1. **TODO theme**: concrete skills, tools, and where you used them.
2. **TODO theme**: …
3. **TODO theme**: …

## Domains of interest (bonus points in scoring)
**TODO** (e.g. health, education, climate)

Domains to avoid: **TODO** (e.g. gambling, adtech)

## Target companies (checked directly in step 1; other job sources are in `sources.md`)
**TODO**: companies whose careers pages Claude should check every run. If a company's jobs are
on Greenhouse, Lever, Ashby or Workable, add its board, e.g. `Acme (ashby:acme)` or the board's
URL, so step 1 lists them with `scripts/ats_jobs.py`.

## Hard filters (skip the job)
**TODO**: edit this list; every line below is an example. Delete what does not apply to you.
- Wrong work mode or location (e.g. on site outside your area, or not remote beyond the
  on-site allowance above).
- Seniority you don't want (e.g. junior roles, or roles managing a team).
- Language required that you don't speak.
- Requires a licence, certificate or security clearance you don't have.
- If you work remotely as a contractor: remote restricted to a country **for legal reasons you
  can't meet as a contractor**: citizenship required, export control (ITAR/EAR, "US person"),
  government / defense work, regulated data that must stay in the country, or "employees
  only, no contractors / W-2 only".

## Scoring rubric (0–100, used in step 1)
| Criterion | Weight |
|---|---|
| Role match (title + core responsibilities vs strongest themes) | 35 |
| Skills overlap (must-have requirements you genuinely meet) | 25 |
| Work mode and location fit | 15 |
| Company type, stage & domain preference | 15 |
| Seniority & compensation signals | 10 |

- Deduct for employment type (e.g. employees only) only when the ad states it, never on a guess.
- **Shortlist threshold: 65.** Jobs scoring at least this are `shortlisted`; the rest are `skipped`.
- **Auto-prepare threshold: 75.** Scheduled runs prepare applications only for jobs scoring at least this, never `board_only` ones.

## Pipeline settings
- **Gmail account connected to Claude: TODO.** If it differs from the email on your CV,
  Claude says so in every report (drafts are created in, and you send them from, the connected account).
- **Browser for web forms: TODO** (e.g. "Chrome profile 'Job search' with the Claude in Chrome
  extension"). Claude only uses this browser for forms.
- **Posting age (optional):** how old a posting on a board that copies jobs, or on Hacker
  News, may be before step 1 skips it (default: about 30 days; a job the employer still lists
  is never skipped for its age).
- **Application format (optional):** page limit and paper size for the CV (default: 2 pages
  A4), and the languages you apply in (default: English; e.g. "German ads in German").
- **Tailoring rules (optional): TODO**, e.g. which title variants are allowed for your own
  company ("Founder & Consultant" for small companies, "Consultant" for large ones), or an
  example sentence for the B2B / country-restricted case:
  > I'm based in <country> (<time zone>) and available as a B2B contractor through
  > <company>, so there's no payroll or visa setup on your side.

## Models
The model each kind of helper runs on (`haiku`, `sonnet` or `opus`). Claude passes it
when it starts the helper. Change a line to change that helper for good, or tell Claude
("use sonnet for tailoring from now on"). Your own conversation's model comes from
`.claude/settings.json`; `/model` changes it for one session (README, "Models").
- search: sonnet (steps 1b and 1: judging lists, hard filters, scoring; Gmail drafts made on their own)
- reader: haiku (reads alert emails, job pages and long lists; decides nothing)
- tailoring: opus (step 2: CV, cover letter, answers, and step 3 drafts for its own jobs)
- forms: sonnet (step 4: fills one web form in the browser)
