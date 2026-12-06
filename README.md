# Job search with Claude

A file-based job application pipeline run by [Claude](https://claude.ai): Claude Code opened in
this folder, or Claude Desktop with the folder connected. It finds remote jobs that fit your
profile, scores them, tailors your LaTeX CV and cover letter to each ad, drafts application
emails in Gmail, and fills web application forms. **Nothing is sent or submitted without your
explicit approval.**

It is **tuned for a candidate based in Europe** looking for remote work, possibly as a B2B
contractor; see [Who this is for](#who-this-is-for) for what that means and how to adapt it.

```
LinkedIn alert emails ─┐
Job boards, HN, ATSs ──┼─► 1. find & score ─► 2. tailor CV/letter ─► 3. Gmail draft ─► you send
Target companies ──────┘                                          └─► 4. fill web form ─► you approve
```

## How it works

| Step | Playbook | What Claude does |
|---|---|---|
| 1b | `instructions/1b_linkedin_alerts.md` | Reads LinkedIn job-alert **emails** (never linkedin.com) and finds each job on the company's own site |
| 1 | `instructions/1_find_jobs.md` | Searches remote job boards, Hacker News "Who is hiring", ATS boards and your target companies; scores every job against your profile; writes a dated shortlist |
| 2 | `instructions/2_tailor_application.md` | Researches the company, maps the ad's keywords to your CV, tailors the CV (ATS-friendly, ≤ 2 pages), writes a cover letter / email / answers, and lists your gaps honestly |
| 3 | `instructions/3_draft_and_notify.md` | Creates a Gmail draft with the PDFs attached and sends you a summary |
| 4 | `instructions/4_browser_forms.md` | Fills the web form in your browser and stops before Submit |

The rules Claude follows are in `CLAUDE.md`. The most important ones:
- **Nothing is invented.** Every claim must trace to your master CV, `projects.md` or
  `profile.md`. Missing requirements go into a "Gaps" list instead of into the CV.
- **Nothing is sent or submitted without you** naming that company in chat ("send Acme",
  "submit Acme").
- **No LinkedIn scraping.** LinkedIn jobs come in only through alert emails.
- **No guessed email addresses**, and links are always plain (no tracking/redirect wrappers).

## Who this is for
The pipeline itself (steps, tracker, tailoring, the approval rules) works for anyone, but
several defaults assume an **EU-based candidate** who wants remote roles in Europe or worldwide,
and may take US-only or single-country remote roles as a **B2B contractor** (through their own
company or a contractor platform):
- Step 1 searches with "Europe", "EMEA", "worldwide" and "CET", uses EU-focused boards
  (e.g. euremotejobs.com), and filters Hacker News for EU/worldwide roles
  (`instructions/1_find_jobs.md`).
- `scripts/linkedin_alerts.py` sorts LinkedIn alert locations into `eu_ok`, `us_only` and
  `unclear` (its `EU_WORDS` and `US_WORDS` lists) and keeps US-only remote jobs as
  "in scope as B2B"; `instructions/1b_linkedin_alerts.md` says the same.
- `instructions/2_tailor_application.md` (section 4b) and the profile's "Tailoring rules"
  explain the B2B contractor setup to US or single-country employers.
- The examples in `data-template/profile/` use EU work authorisation and CET hours.

If that's you, fill in your profile and go. If not, adapt these before your first run:
1. `data/profile/profile.md`: your location and time zone, work authorisation, which
   country-restricted remote roles are in scope (and how), and your working hours.
2. `instructions/1_find_jobs.md`: the region words in "Search terms", the job boards, and the
   Hacker News filter.
3. `scripts/linkedin_alerts.py`: `EU_WORDS` / `US_WORDS` and the `us_only` note in `cmd_ingest`,
   and the matching lines in `instructions/1b_linkedin_alerts.md` (section 2, section 3 item 3,
   "Tuning the alerts").
4. `instructions/2_tailor_application.md` section 4b, if you won't work as a contractor.

Keep such changes in your own private copy of the repo (see [Updating the pipeline](#updating-the-pipeline)).

## Repository layout

```
job-search-claude/            ← this repo (public scaffold)
├── CLAUDE.md                 ← rules Claude reads first, every time
├── instructions/             ← step-by-step playbooks
├── scripts/
│   ├── init_data.sh          ← creates your private data/ folder
│   ├── new_application.sh    ← new application folder from templates + master CV
│   ├── build_pdf.sh          ← .tex → PDF, cleans aux files, checks the text layer
│   ├── check_links.py        ← fails on redirect/tracking-wrapped links
│   ├── check_placeholders.py ← fails on template placeholders left in an application
│   ├── linkedin_alerts.py    ← LinkedIn alert inbox (parses emails, never contacts LinkedIn)
│   ├── tracker.py            ← dedupe / seen / add / set / show rows of applications.csv
│   ├── ats_jobs.py           ← job lists from Greenhouse, Lever, Ashby, Workable boards
│   ├── hn_jobs.py            ← job posts from HN "Ask HN: Who is hiring?"
│   └── webtext.py            ← shared fetch / HTML-to-text helpers for ats_jobs and hn_jobs
├── templates/                ← generic notes/email/answers/cover-letter templates
├── tests/                    ← run_tests.sh: regression tests for scripts/ (synthetic data
│                               and fixtures/ only)
├── data-template/            ← blank skeleton copied to data/ by init_data.sh
└── data/                     ← YOUR data: git-ignored here, its own private repo
    ├── profile/              ← profile.md, application_answers.md, projects.md
    ├── cv/CV_<name>.tex      ← your master CV (never edited per job)
    ├── templates/            ← optional personalised templates (override templates/)
    ├── applications.csv      ← tracker: one row per job
    ├── seen.txt              ← URLs of candidates judged in earlier runs (delete to see them all again)
    ├── applications/         ← one folder per application
    ├── shortlists/           ← one file per search run
    └── linkedin/             ← alert inbox, local_cities.txt
```

Your personal data never touches this repo: `data/` is ignored by `.gitignore` and is a
separate git repository that you can push to a **private** remote. Updating the pipeline is a
plain `git pull` in the top folder; your data is untouched.

### Helper scripts
Fixed, repeatable steps are scripts, so Claude spends no tokens on them; the playbooks say when
to run each one. They need only Python 3 (standard library) and can be run by hand too:

| Script | What it does |
|---|---|
| `scripts/tracker.py` | `dedupe` drops jobs (JSONL) whose URL is already in `applications.csv` or `data/seen.txt`, and keeps a job with the same company + role as a row but another URL, with a note naming that row (HN lines have no company or role, so each HN post Claude considers is checked with `dedupe --url … --company … --role …`); `seen` adds the URLs of the candidates Claude judged (`data/shortlists/YYYY-MM-DD_judged.jsonl`) to `data/seen.txt` (delete it to see every job again); `add` / `set` write a row with checked fields and statuses (`add` refuses only a known URL); `show` prints one row or a compact table. Claude never has to read the whole tracker. |
| `scripts/ats_jobs.py` | Lists a company's open jobs from its public Greenhouse, Lever, Ashby or Workable board feed (`ashby:acme` or the board URL) as JSONL, with the board's own location and remote fields. No title, age or remote filtering (Claude judges fit). |
| `scripts/hn_jobs.py` | Lists the posts of the latest HN "Who is hiring?" thread (HN Algolia API) as JSONL: link, date, the full text and the links of each post. No filtering; Claude judges fit. |

Run `python3 scripts/<name>.py --help` for the options.

## Setup (about 20 minutes)

### 1. Install
The scripts are bash and Python: use **macOS or Linux** (on Windows, use WSL).
- [Claude Code](https://claude.com/claude-code) (recommended) or Claude Desktop.
- LaTeX, so `pdflatex` works in a terminal: macOS `brew install --cask mactex-no-gui`,
  Ubuntu/Debian `sudo apt install texlive-latex-extra texlive-fonts-recommended lmodern`.
- Poppler (`pdfinfo`, `pdftotext`), used to check the page count and the text layer of every
  PDF: macOS `brew install poppler`, Ubuntu/Debian `sudo apt install poppler-utils`.
- Python 3.9+ and `pypdf` (required: `check_links.py` reads the links inside PDFs with it and
  refuses to pass a PDF without it): `python3 -m pip install pypdf`.
- git, with your name and email set (`git config --global user.name …` / `user.email …`).

### 2. Clone and create your data folder
Clone this repository directly (don't fork it: a fork of a public repo is public too):
```bash
git clone https://github.com/mjordanic/job-search-claude.git
cd job-search-claude
```
Then run **one** of these:
```bash
scripts/init_data.sh                                          # data/ as a local git repo
scripts/init_data.sh git@github.com:<you>/job-search-data.git   # same, with a PRIVATE remote for backup
```
To add a remote later: `git -C data remote add origin <url> && git -C data push -u origin main`.

### 3. Personalise your profile
Fill in every **TODO** in:
- `data/profile/profile.md`: your identity and contact details (the email and cover-letter
  templates take your name, email, website, LinkedIn and location from there), target titles,
  strongest themes, hard filters (remote rules, languages, clearance…), salary ask and floor,
  working hours, target companies, scoring rubric and thresholds, and "Pipeline settings"
  (connected Gmail account, browser for forms).
- `data/profile/application_answers.md`: the standard answers forms ask for (contact
  details, work authorisation, notice period, salary…).
- `data/profile/projects.md`: your portfolio projects, with short and long descriptions.
- `data/linkedin/local_cities.txt`: cities where some on-site days are OK (optional).

The more concrete these files are, the better the scoring and the tailoring. Claude may only
claim what is written here or in your CV.

### 4. Add your CV
Replace `data/cv/CV_yourname.tex` with your own master CV in LaTeX, named
`CV_<yourname>.tex` (keep exactly one `CV_*.tex` in `data/cv/`). Tailored copies are named
after it, e.g. `CV_smith_Acme.pdf`.

- The example shows the expected ATS-friendly structure: single column, standard section
  names, `glyphtounicode` for a clean text layer, no tables or icons.
- If your CV is a PDF or Word file, put it in `data/cv/` and ask Claude: *"Convert my CV in
  data/cv/ into data/cv/CV_<name>.tex following the structure of the example"*. Check
  the result line by line: it becomes the source of truth.
- Build it once to check: `scripts/build_pdf.sh data/cv/CV_<name>.tex`

`scripts/new_application.sh` fills your name, email, website, LinkedIn and location into the
templates from `data/profile/profile.md`. Before a draft is created, Claude deletes the
template files the application does not use (cover letter, `answers.md`) and runs
`scripts/check_placeholders.py`, which fails if anything like `{{NAME}}`, "Your Name" or
`you@example.com` is left. To change the wording or layout of the templates (e.g. your own
signature), copy `templates/*.md` and `templates/cover_letter.tex` into `data/templates/` and
edit them there; `new_application.sh` prefers those copies.

### 5. Connect Gmail
Claude Code: add the Gmail connector (claude.ai → Settings → Connectors → Gmail, available
in Claude Code when you're signed in with the same account). Claude Desktop: Settings →
Connectors → Gmail. It's used to read LinkedIn alert emails and to create drafts.

Note: the Gmail connector rewrites links in drafts into `google.com/url?q=…` redirects.
Fix those links in Gmail before you press Send; Claude lists the drafts that contain links.

### 6. Optional
- **LinkedIn job alerts:** on LinkedIn, create daily email alerts for your titles with the
  Remote filter. They must reach the Gmail account connected to Claude (forward them with a
  Gmail filter if needed).
- **Web forms:** install the [Claude in Chrome](https://claude.com/chrome) extension, ideally
  in a separate browser profile, and name it under "Pipeline settings" in your profile.
- **Notifications:** scheduled tasks in Claude Desktop notify the Claude mobile app; a
  Telegram MCP server also works (`instructions/3_draft_and_notify.md`).

## Daily use

Open Claude Code in this folder (or a Claude Desktop chat with the folder connected) and say:

| You say | Claude does |
|---|---|
| "Run a job search." | Steps 1b + 1 → `data/shortlists/<today>.md` + rows in `data/applications.csv` |
| "Prepare applications for #1, #3 and #4." | Step 2 for each → `data/applications/<date>_<Company>_<Role>/` |
| "Prepare an application for <job URL>." | Same, for a job you found yourself |
| "Make the Gmail drafts." | Step 3 → drafts with PDFs attached, status `drafted` |
| "send Acme" | Sends that one draft as it is in Gmail, once you've reviewed it and fixed its links (Claude won't send a draft that still has `google.com/url` links) |
| "Fill in the form for Acme." | Step 4 → fills the form, **stops before Submit** |
| "submit Acme" | Submits that one form and saves proof |
| "I applied to Acme." | Marks it `sent`, follow-up in 7 days |

Track everything in `data/applications.csv`. Commit your progress in `data/`:
```bash
cd data && git add -A && git commit -m "applications $(date +%F)" && git push
```

### Scheduled runs
In Claude Desktop: *"Create a scheduled task, weekdays at 08:40, using my job-search folder:
follow CLAUDE.md, run steps 1b and 1, then step 2 for the top 3 jobs at or above the
auto-prepare threshold in my profile, then
step 3 (drafts only), and notify me with a summary."* Your computer must be on. Scheduled
runs never send or submit anything.

## Updating the pipeline
```bash
git pull            # scaffold updates; data/ is not touched
```
If you change the playbooks for yourself, keep those changes in a branch of your clone, or in
a **private** copy of this repo (create an empty private repository and push your clone to it;
not a GitHub fork, which stays public). Keep personal details (names, companies, salaries) in
`data/profile/`, not in `instructions/`.

## Contributing
Improvements to the playbooks and scripts are welcome; see [CONTRIBUTING.md](CONTRIBUTING.md).
The one hard rule: **no personal data** in issues, pull requests or commits (no real names,
email addresses, CV content, companies you applied to or real alert emails). Use synthetic
examples, and run `tests/run_tests.sh` before opening a pull request. Security problems go
through [SECURITY.md](SECURITY.md), not public issues; everyone follows the
[Code of Conduct](CODE_OF_CONDUCT.md).

## License
[MIT](LICENSE) © Mislav Jordanic.

## Disclaimer
You are responsible for what you send. Review every CV, letter, email and form before it goes
out, and respect the terms of the sites you use (this pipeline deliberately never accesses
LinkedIn).
