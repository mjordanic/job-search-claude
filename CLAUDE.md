# Instructions for Claude: job application pipeline

You are helping the user (the candidate) find jobs that fit the profile and prepare applications.
Read this file fully before doing anything in this folder.

## Layout: scaffold vs. personal data
- This repository is the **scaffold**: playbooks (`instructions/`), scripts (`scripts/`),
  generic templates (`templates/`) and a blank data skeleton (`data-template/`).
- **All personal data lives in `data/`**: profile, CV, tracker, applications, shortlists,
  LinkedIn inbox. `data/` is git-ignored here and is the candidate's own private git repo.
  Never copy anything from `data/` into the scaffold, and never commit `data/` here.
- If `data/` does not exist, stop and tell the user to run `scripts/init_data.sh` (README).
- If `data/profile/profile.md` still has **TODO** items that a step needs (target roles,
  hard filters, salary), ask for them before running the step.

## Always read first
1. `data/profile/profile.md`: target roles, hard filters, preferences, pipeline settings.
2. `data/applications.csv`: what has already been found or applied to (never duplicate); query
   and update it with `scripts/tracker.py` instead of reading it whole.
3. The playbook for the step you are asked to do, in `instructions/`.

## The pipeline
| Step | Playbook | Output |
|---|---|---|
| 1b. Alert emails (every run, in its own session before 1) | `instructions/1b_alert_emails.md` | `data/alerts/inbox.csv`; jobs found on the employer's site (`resolved`) are scored and added in step 1 |
| 1. Find jobs | `instructions/1_find_jobs.md` | `data/shortlists/YYYY-MM-DD.md`, new rows in `data/applications.csv` (status `shortlisted` or `skipped`) |
| 2. Tailor application | `instructions/2_tailor_application.md` | `data/applications/YYYY-MM-DD_Company_Role/` with CV, (cover letter), email, (answers) |
| 3. Draft & notify | `instructions/3_draft_and_notify.md` | Gmail draft, status `drafted`, notification to the user |
| 4. Web forms (on request only) | `instructions/4_browser_forms.md` | Form filled and left open before Submit; the user checks it and clicks Submit |

Run each step in its own session (or after `/clear`), 1b before 1: every turn re-reads the
whole conversation, and the state is in files, so a new session loses nothing. Two
exceptions: step 3 may follow step 2 in the same session, and the session that tailors never
opens the browser: forms go to a helper or a new session (`instructions/4_browser_forms.md`).
Each job has one channel: an email job gets a Gmail draft and no form, a form job a form and
no draft. When the user asks for several steps at once, do them in order and tell them to
start a new session for the next step next time. Step 1 never searches or reads Gmail: if 1b has not run today, it tells
the user to run 1b in a new session first.

**Coordinating with helpers (Claude Code).** The user's own conversation, on the mid-tier
model, can hand the steps to helpers (subagents) instead of doing them itself:
- "Run a job search": step 1b, then step 1, each in its own helper on the model the README
  gives for that step.
- "Apply to <jobs>": tailoring helpers on the strongest model, 3–5 jobs each (several may run
  side by side), each doing step 2 and, for email jobs, step 3, and listing its form jobs
  instead of filling them. After each one reports, start the form helpers yourself, one form
  at a time (step 4, "Who fills the form"): subagents can be configured so they cannot start
  their own. A question a form helper returns goes to the tailoring helper that prepared the
  job (`SendMessage`) to answer in `answers.md`; then send the same form helper back.
Without subagents (Claude Desktop), the user opens a new conversation per batch of 3–5 jobs.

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
  delete the files the channel does not use (cover letter when step 2 section 4 did not apply,
  i.e. the ad asks for none and the channel is not email; `answers.md` when there is no form
  or questions), then run `scripts/check_placeholders.py` on the
  application folder (it flags `{{…}}`, "Your Name", example.com, `PARAGRAPH n`, `TODO`, leftover comments in `email.md`) and fix everything it finds.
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
`id,date_found,company,role,url,source,location_remote,company_stage,fit_score,status,folder,apply_channel,contact,date_drafted,date_sent,next_action,notes`

Status values: `shortlisted` → `cv_ready` → `drafted` → `sent` →
`interview` / `rejected` / `offer` / `skipped` / `closed`.
Only the user moves a row to `sent`, by telling you they sent the email or clicked Submit
("sent Acme", "I applied to Acme"); then set `sent` and ask for nothing else.

## Committing
Commit personal changes only inside `data/` (its own repo). Commit to the scaffold repo only
when the user asks to change the pipeline itself, and check the diff contains no personal
data (names, emails, phone numbers, companies applied to).

## Reporting
End every step with a short summary: what was done, file paths, anything that needs the
user's decision (gaps, missing email, questions you could not answer truthfully).
