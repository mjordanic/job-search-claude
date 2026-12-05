# Job search with Claude

A file-based job application pipeline run by [Claude](https://claude.ai): Claude Code opened in
this folder, or Claude Desktop with the folder connected. It finds remote jobs that fit your
profile, scores them, tailors your LaTeX CV and cover letter to each ad, drafts application
emails in Gmail, and fills web application forms. **Nothing is sent or submitted without your
explicit approval.**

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
│   └── linkedin_alerts.py    ← LinkedIn alert inbox (parses emails, never contacts LinkedIn)
├── templates/                ← generic notes/email/answers/cover-letter templates
├── data-template/            ← blank skeleton copied to data/ by init_data.sh
└── data/                     ← YOUR data: git-ignored here, its own private repo
    ├── profile/              ← profile.md, application_answers.md, projects.md
    ├── cv/CV_<name>.tex      ← your master CV (never edited per job)
    ├── templates/            ← optional personalised templates (override templates/)
    ├── applications.csv      ← tracker: one row per job
    ├── applications/         ← one folder per application
    ├── shortlists/           ← one file per search run
    └── linkedin/             ← alert inbox, local_cities.txt
```

Your personal data never touches this repo: `data/` is ignored by `.gitignore` and is a
separate git repository that you can push to a **private** remote. Updating the pipeline is a
plain `git pull` in the top folder; your data is untouched.

## Setup (about 20 minutes)

### 1. Install
- [Claude Code](https://claude.com/claude-code) (recommended) or Claude Desktop.
- LaTeX, so `pdflatex` works in a terminal: macOS `brew install --cask mactex-no-gui`,
  Ubuntu `sudo apt install texlive-latex-extra`, Windows MiKTeX.
- Python 3.9+. Optional: `pip install pypdf` (lets `check_links.py` read links inside PDFs).

### 2. Clone and create your data folder
```bash
git clone https://github.com/<you>/job-search-claude.git
cd job-search-claude
scripts/init_data.sh                 # creates data/ as its own git repo
# optional: back it up to a PRIVATE remote
scripts/init_data.sh git@github.com:<you>/job-search-data.git   # (instead of the line above)
```

### 3. Personalise your profile
Fill in every **TODO** in:
- `data/profile/profile.md`: target titles, strongest themes, hard filters (remote rules,
  languages, clearance…), salary ask and floor, working hours, target companies, scoring
  rubric, and "Pipeline settings" (connected Gmail account, browser for forms).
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

Optional: copy `templates/*.md` and `templates/cover_letter.tex` into `data/templates/` and
put your name, links and signature in them; `new_application.sh` prefers those copies.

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
| "send Acme" | Sends that one draft (after you've reviewed it) |
| "Fill in the form for Acme." | Step 4 → fills the form, **stops before Submit** |
| "submit Acme" | Submits that one form and saves proof |
| "I applied to Acme." | Marks it `sent`, follow-up in 7 days |

Track everything in `data/applications.csv`. Commit your progress in `data/`:
```bash
cd data && git add -A && git commit -m "applications $(date +%F)" && git push
```

### Scheduled runs
In Claude Desktop: *"Create a scheduled task, weekdays at 08:40, using my job-search folder:
follow CLAUDE.md, run steps 1b and 1, then step 2 for the top 3 jobs scoring ≥ 75, then
step 3 (drafts only), and notify me with a summary."* Your computer must be on. Scheduled
runs never send or submit anything.

## Updating the pipeline
```bash
git pull            # scaffold updates; data/ is not touched
```
If you change the playbooks for yourself, keep those changes in a branch or a fork of this
repo; keep personal details (names, companies, salaries) in `data/profile/`, not in
`instructions/`.

## Disclaimer
You are responsible for what you send. Review every CV, letter, email and form before it goes
out, and respect the terms of the sites you use (this pipeline deliberately never accesses
LinkedIn).
