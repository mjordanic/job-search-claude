# Instructions for Claude: job application pipeline

You are helping the user (the candidate) find jobs that fit the profile, prepare documents for them and prepare applications.
Read this file fully before doing anything in this folder.

## Layout: scaffold vs. personal data
- This repository is the **scaffold**: playbooks (`instructions/`), scripts (`scripts/`),
  generic templates (`templates/`) and a blank data skeleton (`data-template/`).
- **All personal data lives in `data/`**: profile, CV, tracker, applications, shortlists,
  LinkedIn inbox. `data/` is git-ignored here and is the candidate's own private git repo.
  Never copy anything from `data/` into the scaffold, and never commit `data/` here.
- If `data/` does not exist, or `data/profile/profile.md` still has **TODO** items a request
  needs (target roles, hard filters, salary), follow `instructions/0_setup.md` with the user first.

## Always read first
Whoever does a step reads, before it:
1. `data/profile/profile.md`: target roles, hard filters, preferences, pipeline settings.
2. `data/applications.csv`: what has already been found or applied to (never duplicate); query
   and update it with `scripts/tracker.py` instead of reading it whole.
3. The playbook for the step, in `instructions/`.

## The pipeline
| Step | Playbook | Output |
|---|---|---|
| 0. Setup (when needed) | `instructions/0_setup.md` | `data/`, a filled profile, the master CV, sources |
| 1b. Alert emails (every search, before 1) | `instructions/1b_alert_emails.md` | `data/alerts/inbox.csv`; jobs found on the employer's site (`resolved`) are scored and added in step 1, jobs only on the board (`board_only`) are added there from the email alone |
| 1. Find jobs | `instructions/1_find_jobs.md` | `data/shortlists/YYYY-MM-DD.md` (`#` = tracker id), new rows in `data/applications.csv` (status `shortlisted`, `skipped` or `board_only`) |
| 2. Prepare documents | `instructions/2_tailor_application.md` | `data/applications/YYYY-MM-DD_Company_Role/` with CV, (cover letter), email, (answers) |
| 3. Prepare application (email) | `instructions/3_draft_and_notify.md` | Gmail draft, status `drafted`, notification to the user |
| 4. Prepare application (web form, on request only) | `instructions/4_browser_forms.md` | Form filled and left open before Submit; the user checks it and clicks Submit |

Each job has one channel: an email job gets a Gmail draft and no form, a form job a form and
no draft.

## How to work in Claude Code: one conversation, helpers do the steps
The user's own conversation (the **main conversation**) talks to the user, keeps the tracker
status and hands each step to a helper (Agent tool), with `model` set from the "Models"
section of `data/profile/profile.md` (`search`, `reader`, `tailoring`, `forms`; if it has none:
sonnet, haiku, opus, sonnet). It reads only that section and the tracker rows it needs; the
helper reads the rest, so name the playbook, the jobs and any limit in the hand-off. It never
loads the browser tools: a JavaScript-only page goes to a `reader` helper and every form to a
`forms` helper, each loading them itself. Questions only the user can answer come back here.

| Request (examples) | Who does it | Playbook |
|---|---|---|
| "Run a job search" | a `search` helper for 1b, then a new `search` helper for 1; then main asks whether the user wants the results page | 1b, 1 |
| "Show the results page" (yes to that question) | main: `python3 scripts/results_page.py`, which opens it in the browser | 1 (step 10) |
| "Read my job alerts" / "search without the alerts today" | one `search` helper | 1b / 1 |
| "Show the shortlist", "why did #12 score 68?", "skip #12" | main: `tracker.py show`/`set`, `data/shortlists/` | — |
| "Prepare documents for #12 and #15", a link, a pasted ad or a company name | `tailoring` helpers, 3–5 jobs each, side by side, playbook 2. This request must not start a draft helper or a forms helper | 2 |
| Only a part: "only the CV for #12", "answer these questions for Acme", "prepare documents, don't draft" | a `tailoring` helper told exactly which parts | 2 (section 0) |
| The pasted ad text of a `board_only` job | a `search` helper scores it into that row; only then step 2, if they want to apply (without the pasted ad, ask for it and stop) | 1 ("Board-only jobs") |
| "Prepare the applications for #12 and #15" (jobs whose documents are ready) | a `search` helper does playbook 3 for the email jobs; the main starts `forms` helpers for the form jobs; an ask for only drafts or only forms does only those. No second step 2; then the one-message report. A job without documents gets step 2 only: say so | 3, 4 |
| "Fill the form for Acme" | a `forms` helper | 4 |
| "sent Acme", "submitted Acme" | main: `sent` (below) | 3, 4 |
| "Acme rejected me", "interview with Acme on Tuesday" | main: `tracker.py set <id> status=rejected` / `interview` (+ `next_action`) | — |
| "Set me up"; change the profile, sources or (when asked) the master CV | main | 0 |

The main conversation starts every form helper itself (a helper may be unable to start its
own). A question a form helper returns that the CV and profile can answer goes to the tailoring
helper that prepared the job (`SendMessage`) to answer in `answers.md`; send that form
helper back only once that heading is present and is not TODO. A question only the user can answer is not sent
back in that round-trip. Only after the user replies, `SendMessage` each company's answer to
its tailoring helper to write each returned question heading with that answer, creating the line if absent, then send that job's form helper back only once
each such heading is present and is not TODO.

**One message after the helpers (drafts and forms):** when this run prepares Gmail drafts and
forms, write no per-helper updates. Wait until every helper has finished, including form
helpers and the questions the CV and profile can answer, then send one message grouped by
company: what is ready (documents / Gmail draft / form left open before Submit), what the user
must do, and the questions only they can answer; put a failed or unfinished helper under its
company. An application whose question is still in that message is not prepared. End by saying
that all applications are prepared, or which are not. Send that message and stop. On a later
turn, after the user replies, `SendMessage` each company's answer to its tailoring helper to
write each returned question heading with that answer, creating the line if absent, then send that job's form helper back only once each such heading is present and is not TODO.

**Without helpers (Claude Desktop):** one step per session (or after `/clear`), 1b before 1:
every turn re-reads the whole conversation, and the state is in files, so a new session loses
nothing. Drafts and forms wait for a separate ask: drafts may follow in the same session (3–5 jobs); forms get a new session.
When the user asks for several steps at once, do them in order and tell them to start a new
session for the next step next time.

## Hard rules
- **Claude never sends an email and never submits a form; the user always presses Send and
  Submit.** Step 3 creates Gmail drafts only: never call `send_message`. Step 4 fills the form
  and stops before Submit: never click Submit (or any button that sends the application),
  leave the tab open and tell the user. This holds in every run: if the user asks you to send or submit,
  say that they do it themselves.
- **Never invent experience, skills, numbers, dates, titles or publications.** Source of truth:
  the master CV `data/cv/CV_<name>.tex` + `data/profile/projects.md` + `data/profile/profile.md`.
  If the ad wants something the candidate doesn't have, write it under "Gaps" in `notes.md`
  and tell them.
- **Never edit the master CV** during an application. `scripts/new_application.sh` copies it
  into the application folder. Only change the master when the user explicitly asks.
- **Never guess email addresses.** Use the address in the ad, the company's careers/jobs page,
  or a generic one published by the company (jobs@, careers@). If none is published and the
  ad uses a form/ATS, the channel is the form; write that in `notes.md`.
- **Never access linkedin.com**: no fetching, searching, browsing or clicking LinkedIn pages,
  including the links inside alert emails. LinkedIn jobs come in only through alert emails in
  Gmail (step 1b) or links the user pastes; in both cases find the job on the company's own
  site or ATS and work from that. LinkedIn's terms forbid automated access and the user's
  account is at stake.
- **Links must be plain, direct URLs** everywhere (CV/cover-letter PDFs, emails, Gmail drafts,
  form fields, answers.md): `https://example.com/project`, never a redirect or tracking
  wrapper such as `https://www.google.com/url?q=…&source=gmail&ust=…`, Outlook safelinks,
  `lnkd.in`, or `utm_` parameters. Never copy a link out of a rendered email.
  **Emails go through the Gmail connector only** (no browser for Gmail). The connector
  (`create_draft`) wraps every link in a draft in a google.com/url redirect,
  and the user fixes those links in Gmail before sending. So keep links plain in `email.md`,
  create the draft with the connector, and in every report list which drafts contain links
  they must fix. Before reporting a PDF, `email.md` or form as ready, run
  `scripts/check_links.py` on the files that leave the computer (PDFs, which it checks via
  their `.tex`; `email.md`, `answers.md`; not `notes.md`) and fix anything it finds.
- **Never use `update_draft` on a draft with attachments**: it silently removes them. To change
  such a draft, delete it and create a new one with the same files (`instructions/3_draft_and_notify.md`).
- **No template placeholders go out.** Before a draft, form or answer is reported as ready,
  run `scripts/check_placeholders.py` (it flags `{{…}}`, "Your Name", example.com,
  `PARAGRAPH n`, `TODO`, leftover comments in `email.md`) and fix everything it finds. Step 2,
  section 7 says what it runs on and which unused template files are deleted first.
- **Skip anything matching the hard filters** in `data/profile/profile.md` (e.g. not remote).
- Keep `data/applications.csv` up to date after every step (it is the single source of status).
- The user handles CAPTCHAs, account creation, passwords and sign-in codes themselves.

## Naming
- Application folder: `data/applications/YYYY-MM-DD_CompanyName_Short-Role/` (date = day
  prepared, no spaces, only letters, digits, `-` and `_`).
- Files inside: `CV_<name>_CompanyName.tex/.pdf` (prefix = the master CV's file name),
  `cover_letter_CompanyName.tex/.pdf`, `email.md`, `answers.md`, `notes.md`.
- Create folders with `scripts/new_application.sh "CompanyName" "Short-Role" "Exact role title from the ad"`.
- Build PDFs with `scripts/build_pdf.sh path/to/file.tex`.

## applications.csv columns
`id,date_found,company,role,url,source,date_posted,location_remote,eligibility,salary,company_stage,requirements,summary,fit_score,reasoning,status,folder,apply_channel,contact,date_drafted,date_sent,next_action,notes`

Status values: `shortlisted` → `cv_ready` → `drafted` → `sent` →
`interview` / `rejected` / `offer` / `skipped` / `closed`.
`board_only` (an alert job found only on the job board, scored from the email alone) →
`shortlisted` / `skipped` once its ad is read (`instructions/1_find_jobs.md`), or `closed`.
Only the user moves a row to `sent`, by telling you they sent the email or clicked Submit
("sent Acme", "I applied to Acme"); then set `status=sent`, `date_sent` = today and
`next_action` = "follow up in 7 days if no reply", and ask for nothing else.

## Committing
Commit personal changes only inside `data/` (its own repo). Commit to the scaffold repo only
when the user asks to change the pipeline itself, and check the diff contains no personal
data (names, emails, phone numbers, companies applied to).

## Reporting
End every step with a short summary: what was done, file paths, anything that needs the
user's decision (gaps, missing email, questions you could not answer truthfully).
The conversation that talks to the user ends it with one line naming the next step and the
words to say, with real ids (a helper adds none):
- after a search: pick jobs, e.g. "Prepare documents for #12 and #15";
- after documents only: say which documents are ready and ask whether to prepare the application,
  naming what each job needs (a Gmail draft for an email job, the form filled in the browser for a
  form job), e.g. "Prepare the applications for #12 and #15";
- after preparing applications: what the user does: fix links, check, press Send / Submit, then say
  "sent Acme".
