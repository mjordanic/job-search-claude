# Job search with Claude

A file-based job application pipeline run by [Claude](https://claude.ai): Claude Code opened in
this folder, or Claude Desktop with the folder connected. It finds jobs that fit your
profile in the sources you list, scores them, tailors your LaTeX CV and cover letter to each ad, drafts application
emails in Gmail, and fills web application forms. **Claude never sends or submits
anything: you press Send and Submit.**

**It works only with Claude:** Claude Code or Claude Desktop, signed in to a Claude account
([What you need](#what-you-need)). It does not run in other agents (Codex, Grok Build, Cursor,
Gemini CLI, ...), because it relies on Claude's Gmail connector, the Claude in Chrome extension,
Claude Code helpers (the Agent tool, with Haiku, Sonnet and Opus as model names), `CLAUDE.md` and
`.claude/settings.json`.

It is meant for any field, location and work mode. So far it has been used by one person, from
the EU, for remote tech roles; see [Who this is for](#who-this-is-for) for what that means.

```
Job-alert emails ──────┐
Job boards, HN, ATSs ──┼─► 1. find & score ─► 2. prepare documents ─► 3. Gmail draft ─► you send
Target companies ──────┘                                             └─► 4. fill web form ─► you submit
```

## How it works

Step 2 is **prepare documents**. Steps 3 and 4 are **prepare application**: a Gmail draft for an
email job, a filled form for a form job.

| Step | Playbook | What Claude does |
|---|---|---|
| 0 | `instructions/0_setup.md` | Only when needed: creates `data/`, asks for your profile, converts your CV, sets up your sources |
| 1b | `instructions/1b_alert_emails.md` | Reads job-alert **emails** from the boards you list (LinkedIn, Wellfound, ...; never linkedin.com) and finds each job on the company's own site; jobs only on the board are listed for you to open |
| 1 | `instructions/1_find_jobs.md` | Searches the job sources you list in `data/profile/sources.md` (alert emails, boards, your target companies, web search); scores every job against your profile; writes a dated shortlist |
| 2 | `instructions/2_tailor_application.md` | Researches the company, maps the ad's keywords to your CV, tailors the CV (ATS-friendly, ≤ 2 pages), writes a cover letter / email / answers, and lists your gaps honestly |
| 3 | `instructions/3_draft_and_notify.md` | Creates a Gmail draft with the PDFs attached (never sends it) and sends you a summary |
| 4 | `instructions/4_browser_forms.md` | Fills the web form in your browser and stops before Submit |

The rules Claude follows are in `CLAUDE.md`. The most important ones:
- **Nothing is invented.** Every claim must trace to your master CV, `projects.md` or
  `profile.md`. Missing requirements go into a "Gaps" list instead of into the CV.
- **Claude never sends or submits.** It prepares Gmail drafts and filled forms; you press Send
  and Submit, then tell it ("sent Acme") so it can update the tracker.
- **No LinkedIn scraping.** LinkedIn jobs come in only through alert emails.
- `.claude/settings.json` adds a partial safety net: it blocks the claude.ai Gmail connector's
  send, reply, forward and `update_draft` tools, WebFetch on linkedin.com and lnkd.in, and
  plain `curl`/`wget` commands naming linkedin.com. The browser and every other route rely on
  the written rules alone.
- **No guessed email addresses**, and links are always plain (no tracking/redirect wrappers).

## Who this is for
1. **Who has used it:** one person so far, looking for remote data science / AI roles from the
   EU, as an employee or as a contractor for country-restricted roles. Other fields and
   locations are supported by design and not yet proven in use.
2. **What is field-neutral:** the profile, scoring, tailoring, drafts and forms.
3. **What leans to tech:** the two bundled fetchers (`ats_jobs.py` reads four applicant-tracking
   systems used mostly by tech employers; `hn_jobs.py` reads Hacker News), the first example
   source set in `data-template/profile/sources.md`, and the setup (terminal, git, LaTeX CV,
   macOS / Linux / WSL, Claude Code).
4. **Sources are yours:** the pipeline reads what you list in `data/profile/sources.md`; on the
   first search Claude helps you fill it in. Large general boards (Indeed, StepStone, Glassdoor,
   LinkedIn) refuse automated reading; they reach the pipeline only through alert emails you
   set up. Coverage is your alerts, employers' own pages, and boards that can be read.
5. **Regional defaults:** two pages A4, English, EU examples; each can be changed in the
   profile ("Pipeline settings"). The contractor route for country-restricted remote roles is
   optional.
6. **Weak fits:** applications that are long sign-in forms with a statement instead of a CV;
   packs that need extra attachments (certificates: add them to the draft yourself); jobs that
   are not posted online.
7. **Email:** Gmail only.
8. **Cost:** about $2 for a search and $1.80 for one application with a web form (tailoring
   about $1.00, eligibility check about $0.09, form helper about $0.43, the preparing session's
   share of the form step about $0.28), in one user's runs ([What it costs](#what-it-costs)).

## Repository layout

```
job-search-claude/            ← this repo (public scaffold)
├── CLAUDE.md                 ← rules Claude reads first, every time
├── .claude/settings.json     ← default model; denies Gmail send tools and some LinkedIn fetching
├── instructions/             ← step-by-step playbooks (0_setup.md only when something is missing)
├── scripts/
│   ├── init_data.sh          ← creates your private data/ folder
│   ├── new_application.sh    ← new application folder from templates + master CV
│   ├── build_pdf.sh          ← .tex → PDF, cleans aux files, checks the text layer
│   ├── check_links.py        ← fails on redirect/tracking-wrapped links (for a PDF it checks its .tex)
│   ├── check_placeholders.py ← fails on template placeholders left in an application
│   ├── alert_emails.py       ← job-alert inbox (bookkeeping only, never contacts a job board;
│   │                           ingest skips duplicates of tracker rows by the same 183-day rule;
│   │                           record adds a board-only job to the tracker, once)
│   ├── tracker.py            ← dedupe / seen / add / set / show rows of applications.csv
│   ├── ats_jobs.py           ← job lists from Greenhouse, Lever, Ashby, Workable boards
│   ├── hn_jobs.py            ← job posts from HN "Ask HN: Who is hiring?"
│   └── webtext.py            ← shared fetch / HTML-to-text helpers for ats_jobs and hn_jobs
├── templates/                ← generic notes/email/answers/cover-letter templates
├── tests/                    ← run_tests.sh: regression tests for scripts/ (synthetic data
│                               and fixtures/ only)
├── data-template/            ← blank skeleton copied to data/ by init_data.sh
└── data/                     ← YOUR data: git-ignored here, its own private repo
    ├── profile/              ← profile.md, sources.md, application_answers.md, projects.md
    ├── cv/CV_<name>.tex      ← your master CV (never edited per job)
    ├── templates/            ← optional personalised templates (override templates/)
    ├── applications.csv      ← tracker: one row per job
    ├── seen.txt              ← URLs of candidates judged in earlier runs (delete to see them all again)
    ├── applications/         ← one folder per application
    ├── shortlists/           ← one file per search run
    └── alerts/               ← job-alert inbox
```

Your personal data never touches this repo: `data/` is ignored by `.gitignore` and is a
separate git repository that you can push to a **private** remote. Updating the pipeline is a
plain `git pull` in the top folder; your data is untouched.

### Helper scripts
Fixed, repeatable steps are scripts, so Claude spends no tokens on them; the playbooks say when
to run each one. They need only Python 3 (standard library) and can be run by hand too:

| Script | What it does |
|---|---|
| `scripts/tracker.py` | `dedupe` drops jobs (JSONL) whose URL is already in `applications.csv` or `data/seen.txt`, and drops as a duplicate a job whose company + role (case and punctuation ignored) match a row found in the last 183 days, naming that row; a match with an older row, with a `skipped` row when the new posting gives another location, or with a recent `board_only` row (it is that row's employer posting, filled into it with `set`), is kept with a note naming the row, for Claude to judge (HN lines have no company or role, so each HN post Claude considers is checked with `dedupe --url … --company … --role …`); `seen` adds the URLs of the candidates Claude judged (`data/shortlists/YYYY-MM-DD_judged.jsonl`) to `data/seen.txt` (delete it to see every job again); `add` / `set` write a row with checked fields and statuses (dates, scores and text lengths are validated; `add` refuses a known URL, a `board_only` job without its reasoning, and a `shortlisted` or `skipped` job without its reasoning and, unless it is added with `--list-line` as never opened, its requirements, salary and eligibility); an older tracker gets the new columns on the next write; `show` prints one row or a compact table. Claude never has to read the whole tracker. |
| `scripts/ats_jobs.py` | Lists a company's open jobs from its public Greenhouse, Lever, Ashby or Workable board feed (`ashby:acme` or the board URL) as JSONL, with the board's own location and remote fields. No title, age or remote filtering (Claude judges fit). |
| `scripts/hn_jobs.py` | Lists the posts of the latest HN "Who is hiring?" thread (HN Algolia API) as JSONL: link, date, the full text and the links of each post. No filtering; Claude judges fit. |
| `scripts/results_page.py` | Makes the results page of one search from `applications.csv` alone (no ad is read again) and opens it in your browser: `data/reports/results-YYYY-MM-DD.html` (`--date` for another day, `--no-open` to only write it). |

Run `python3 scripts/<name>.py --help` for the options.

## Setup (about 20 minutes)

### What you need

**Required:**
- [Claude Code](https://claude.com/claude-code) (recommended) or Claude Desktop.
- A claude.ai account on a paid plan (Pro, Max, Ultra, Team or Enterprise), used to sign in. The
  free plan does not include Claude Code. Claude Code also runs on an API key or a `claude
  setup-token` token (`CLAUDE_CODE_OAUTH_TOKEN`), but it then loads no claude.ai connectors (no
  Gmail) and Chrome integration stays off.
- The Gmail connector ([step 5](#5-connect-gmail)).
- LaTeX, Poppler, Python and git ([step 1](#1-install)).

**Optional** ([step 6](#6-optional)):
- The Claude in Chrome extension, for filling web forms.
- Claude Desktop, for [scheduled runs](#scheduled-runs).

No global Claude settings (`~/.claude`) are needed: the project ships its own
`.claude/settings.json`. Outside this folder you set your git name and email, connect Gmail in your
claude.ai account and, for web forms, turn on Chrome integration ([step 6](#6-optional)).

Short way: install the tools (step 1), clone (step 2), start `claude` in the folder and say
**"Set me up."** Claude creates `data/`, asks for your profile in a few rounds, converts your CV
and tells you what is still missing (`instructions/0_setup.md`). The steps below do the same by hand.

### 1. Install
The scripts are bash and Python: use **macOS or Linux** (on Windows, use WSL).
- [Claude Code](https://claude.com/claude-code) (recommended) or Claude Desktop, signed in with
  your claude.ai account.
- LaTeX, so `pdflatex` works in a terminal: macOS `brew install --cask mactex-no-gui`,
  Ubuntu/Debian `sudo apt install texlive-latex-extra texlive-fonts-recommended lmodern`.
- Poppler (`pdfinfo`, `pdftotext`), used to check the page count and the text layer of every
  PDF: macOS `brew install poppler`, Ubuntu/Debian `sudo apt install poppler-utils`.
- Python 3.9+ (standard library only; nothing to `pip install`).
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
  strongest themes, hard filters (work mode and location, languages, licences…), salary ask and floor,
  working hours, target companies, scoring rubric and thresholds, and "Pipeline settings"
  (connected Gmail account, browser for forms).
- `data/profile/sources.md`: where step 1 looks for jobs. Optional: if you leave it as it is,
  Claude asks about your field, location and work mode on the first search and fills it in
  with you. It ships two commented example sets ("remote tech roles, EU-based" and "on-site,
  any field").
- `data/profile/application_answers.md`: the standard answers forms ask for (contact
  details, work authorisation, notice period, salary…).
- `data/profile/projects.md`: your portfolio projects, with short and long descriptions.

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
Claude Code: add the Gmail connector (claude.ai → Settings → Connectors → Gmail). It appears in
Claude Code when you're signed in there (`/login`) with the same claude.ai account; it is not
loaded while an API key such as `ANTHROPIC_API_KEY` is active (`/status` shows which is in use),
or while a `claude setup-token` token (`CLAUDE_CODE_OAUTH_TOKEN`) is in use.
Claude Desktop: Settings → Connectors → Gmail. On Team and Enterprise plans an owner has to enable
Gmail for the organization first. It's used to read job-alert emails and to create drafts.

Note: the Gmail connector rewrites links in drafts into `google.com/url?q=…` redirects.
Fix those links in Gmail before you press Send; Claude lists the drafts that contain links.

`.claude/settings.json` denies the connector's `send_message`, `reply`, `forward` and
`update_draft` tools by name. The names depend on how Gmail was connected: these
(`mcp__claude_ai_Gmail__…`) are the claude.ai connector's. If yours differ (type `/mcp` or
`/permissions` in Claude Code to see them), copy the deny rules with your names into
`.claude/settings.local.json`: a rule that names another tool protects nothing.

### 6. Optional
- **Job-alert emails:** on each board you want (LinkedIn, Wellfound, Indeed, StepStone, ...),
  create saved searches with daily email alerts for your titles, location and work mode. If
  the board emails another address than the Gmail account connected to Claude, add a Gmail
  filter there that forwards that board's sender to the connected account. Then add one row
  per board to `data/profile/sources.md` (`alert email: from:<sender>`).
- **Web forms:** install the [Claude in Chrome](https://claude.com/chrome) extension, ideally
  in a separate browser profile, and name it under "Pipeline settings" in your profile. In
  Claude Code, turn on Chrome integration: start with `claude --chrome`, or run `/chrome` and
  choose to enable it by default. It needs a `/login` with your claude.ai account (not an API key
  or a `claude setup-token` token) and does not work in WSL.
- **Notifications:** for [scheduled runs](#scheduled-runs), the summary is in the scheduled task's
  own completion notification in Claude Desktop, which needs nothing installed
  (`instructions/3_draft_and_notify.md`).

## How to use

Open a terminal in the repository folder and start Claude Code:

```bash
cd job-search-claude
claude
```

Then say what you want in plain words, in this one conversation. It hands the heavy work to
helpers (separate Claude sessions it starts itself, each on the model the job needs) and tells
you what they did. Everything is saved in `data/`, so you can stop at any point and go on in a
new conversation; a new conversation each day costs less than carrying yesterday's along.

**Claude never sends an email and never submits a form. You press Send and Submit.**

First time, or something is not filled in yet:

> Set me up.

### 1. Search for jobs

> Run a job search.

Claude reads your job-alert emails and finds each job on the employer's own site, then
searches the sources in `data/profile/sources.md`, scores every job against your profile and
writes `data/shortlists/<date>.md`. You get the top jobs with their number, score, reason and
link. On the first search it asks for your field, location and work mode and proposes sources.

Other ways to say it:

> Read my job alerts.
>
> Run a job search without the alert emails today.
>
> Add https://example.org/jobs to my sources.

May need you: alert jobs that match several postings (you choose), and jobs that exist only
on the job board. Those are in the tracker as `board_only`, scored roughly from the email, and
listed in the shortlist under "Open on the board yourself": open them yourself, and paste an
ad's text to have it scored in full.

After a search Claude asks whether you want the **results page**. It is a local HTML file that
opens in your browser, with no server and nothing sent anywhere:

- the jobs whose ad was read, best score first: company, role (a link to the ad), score,
  recommendation (apply = shortlisted, skip = skipped), reasoning, summary and requirements;
- below, the jobs found only on a job board, with what the alert email told;
- a slider that stays at the bottom of the window, to move a wide table sideways;
- **Prepare documents** buttons to pick jobs, a feedback box, and **Copy request**, which copies a
  message such as `Prepare documents for #12, #15. Feedback: …` for you to paste into Claude.

### 2. Choose jobs

> Show me today's shortlist.
>
> Show everything shortlisted that I have not applied to.
>
> Why did #12 score 68? What are the gaps?
>
> Skip #14: the office is too far.

The `#` is the job's number in the tracker (`data/applications.csv`), so "#12" means the same
job on every day. A company name works too.

### 3. Prepare documents

> Prepare documents for #12, #15 and Example Co.

For each job Claude checks that you can apply (country, work mode), researches the company,
tailors a copy of your CV, writes a cover letter when the ad asks for one or the application
goes by email, and answers the form's questions. Anything the ad wants and you do not have
goes into a "Gaps" list, never into the CV. Drafts and forms wait until you ask (next section).

Give it 3–5 jobs at a time. May need you: a job whose country list leaves yours out; answers
only you know (marked TODO); CAPTCHAs, accounts and sign-in codes.

### 4. Only a part, and prepare application

> Tailor my CV for #12. No cover letter, no form.
>
> Add a cover letter to the documents you prepared for Example Co.
>
> Answer these application questions for Acme, at most 150 words each: "Why us?", "Describe a
> project you led."
>
> Prepare documents for #12 and #15.

Later:

> Prepare the applications for #12 and #15.

- **Email job:** a Gmail draft with the PDFs attached. Fix the links in the draft (Gmail's
  connector wraps them), read it, press Send.
- **Form job:** the form is filled in your Chrome and left open before Submit. Check it, tick
  the consent boxes, press Submit.

Then say:

> sent #12
>
> submitted Example Co

Claude does only what you asked, in the job's existing folder when there is one, and writes
what it left out in the folder's `notes.md`.

### 5. A job you found yourself

> Prepare documents for this job: https://jobs.example.org/acme/senior-analyst
>
> Prepare documents for this job at Acme: (paste the description)
>
> Does Acme have anything open that fits me?
>
> I saw "Senior Analyst" at Acme on LinkedIn.

Claude checks it like a searched job (duplicates, hard filters, score) and adds it to the
tracker first. For a pasted description it looks for the same posting on the company's site
(for the apply channel); for a company name it lists the open jobs that fit and you pick.
Claude never opens LinkedIn: give it the company and the title, and it finds the posting on
the company's own site.

### 6. Afterwards

> Acme invited me to an interview on Tuesday.
>
> Example Co rejected me.
>
> Add my new project to my profile.
>
> Shortlist from 60 points instead of 65.

Save your data when you like:
`cd data && git add -A && git commit -m "applications $(date +%F)" && git push`.

### What you always do yourself

- Press Send and Submit, and tell Claude afterwards.
- Fix the links in each Gmail draft before sending.
- Tick consent boxes; solve CAPTCHAs; create accounts; type passwords and sign-in codes.
- Read every CV, letter and answer before it goes out.

### Models

| Who | Default | Why |
|---|---|---|
| Your conversation | Sonnet | It routes, keeps the tracker and talks to you; Opus rates would buy nothing there |
| `search`: steps 1b and 1, Gmail drafts on their own | Sonnet | It judges, applies the hard filters and scores, which needs more than Haiku, but writes little |
| `reader`: alert emails, job pages, long job lists | Haiku | Reading only: it turns a long email or page into a few lines and decides nothing; the `search` helper confirms every drop. Cheap and accurate enough (17 Haiku readers cost $0.30 together in one search) |
| `tailoring`: CV, cover letter, answers | Opus | This is what the employer reads, and where "nothing is invented" is checked: quality matters most here |
| `forms`: one web form at a time | Sonnet | It copies prepared answers only. Haiku was tried on five real forms and left a required field empty while reporting it filled |

Forms and JavaScript-only pages always run in a helper: loading the browser tools into a long
conversation makes Claude Code send the whole conversation again at the full price.

To change a model:

- **A helper, for good:** edit the line under "Models" at the end of
  `data/profile/profile.md` (`haiku`, `sonnet` or `opus`), or tell Claude: "use sonnet
  for tailoring from now on". It is your data, so `git pull` never changes it.
- **A helper, once:** say it. "Prepare documents for #12; use Sonnet for the tailoring."
- **Your conversation, now:** `/model opus` (or another). It lasts for this session: the next
  start in this folder uses the project's setting again.
- **Your conversation, from the start:** `claude --model opus` for one start, or for good
  `"model": "opus"` in `.claude/settings.local.json` (yours, git-ignored). The shipped
  `.claude/settings.json` sets Sonnet; an `ANTHROPIC_MODEL` environment variable, `--model` or
  `/model` win over it.
- **Every helper at once:** the environment variables `CLAUDE_CODE_SUBAGENT_MODEL=<model>`
  and `CLAUDE_CODE_SUBAGENT_MODEL_FORCE=1` put all helpers (readers, tailoring, forms) on one
  model. A blunt switch; the Models section is the precise one.

### What it costs

One user's runs at list prices (December 2026), with the default models, each step then run
in its own session; the single-conversation route above has not been measured as a whole:

- A search: about $1.90 (alert emails $0.87, search $1.03). The same search in one session on
  Opus, without helpers, cost $5.19.
- One application with a web form: about $1.80 (tailoring about $1.00, eligibility check about
  $0.09, form helper about $0.43, the preparing session's share of the form step about $0.28).
  A job the eligibility check stopped before tailoring: $0.06.

Your costs depend on how many alerts, sources and jobs you have. On a Pro, Max or Ultra
subscription these dollar figures are API-equivalent usage, not a bill: the runs count against your
plan's limits (usage credits, if you turn them on, are charged).

### Without helpers (Claude Desktop)

Claude Desktop has no helpers, so do one step per conversation (or `/clear` between steps):
"Read my job alerts", then "Run a job search", then "Prepare documents for #12, #15 and
#16" (3–5 jobs). "Prepare the applications for #12, #15 and #16" is the next ask: drafts may
follow in the same conversation, and each form is a new one. Pick the model from the table with the model menu before each step. Each
conversation re-reads itself on every turn, so mixing steps would pay for the alert emails
again on every turn of the search.

### Scheduled runs
In Claude Desktop, create three scheduled tasks, so step 1b, step 1 and the tailoring each get
their own session: *"Create a scheduled task, weekdays at 08:30, using my job-search folder:
follow CLAUDE.md and run step 1b."*, *"Create a scheduled task, weekdays at 08:50, using my
job-search folder: follow CLAUDE.md and run step 1."* and, at a time after step 1 has
finished, *"Create a scheduled task, weekdays at 09:30, using my job-search folder: follow
CLAUDE.md, run step 2 for the top 3 jobs at or above the auto-prepare threshold in my profile
in today's shortlist that are not prepared yet (none from "Open on the board yourself"), then step 3 (drafts only), and notify me with
a summary."* Your computer must be on. Scheduled runs never send or submit anything.

## Updating the pipeline
```bash
git pull            # scaffold updates; data/ is not touched
```
`git pull` never changes `data/`. When `data-template/profile/` gains something new, copy it
into your own files: for example the "Models" section of `profile.md` (without it Claude uses
the defaults) and the "Alert senders" notes at the end of `sources.md` (step 1b reads each
board's notes from there; for a board with none it uses the shipped ones and offers to copy
them).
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
