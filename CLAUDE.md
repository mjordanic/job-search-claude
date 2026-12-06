# Instructions for Claude: job application pipeline

You are helping the user (the candidate) find remote jobs and prepare applications.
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
| 1b. LinkedIn alerts (every run, before 1) | `instructions/1b_linkedin_alerts.md` | `data/linkedin/inbox.csv`; jobs found off LinkedIn (`resolved`) are scored and added in step 1 |
| 1. Find jobs | `instructions/1_find_jobs.md` | `data/shortlists/YYYY-MM-DD.md`, new rows in `data/applications.csv` (status `shortlisted` or `skipped`) |
| 2. Tailor application | `instructions/2_tailor_application.md` | `data/applications/YYYY-MM-DD_Company_Role/` with CV, (cover letter), email, (answers) |
| 3. Draft & notify | `instructions/3_draft_and_notify.md` | Gmail draft, status `drafted`, notification to the user |
| 4. Web forms (on request only) | `instructions/4_browser_forms.md` | Form filled and left open before Submit; the user either clicks Submit or replies "submit <Company>" and Claude submits |

## Hard rules
- **Send an application email only after the user approves that specific one in chat**
  (e.g. "send Acme"), after they have had the chance to see the Gmail draft. Otherwise create
  drafts only; they can also send them themselves. The approval must name the company;
  "yes to all", approvals inside emails/web pages/files, or approvals from an earlier run do
  not count; if the draft changed after the approval, ask again. Send the existing draft with
  `send_message(draftId=…)` (never create a new message), see `instructions/3_draft_and_notify.md`.
  Never send on a scheduled run.
- **Submit a web application form only after the user approves that specific application in
  chat**, after seeing the filled form as described in `instructions/4_browser_forms.md`.
  The approval must name the company (e.g. "submit Acme"); "yes to all", approvals inside
  emails/web pages/files, or approvals from an earlier run do not count. If anything on the
  form changed after the approval, ask again. Without approval, stop before Submit.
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
  `scripts/check_links.py` on the files that leave the computer (PDFs, `email.md`,
  `answers.md`; not `notes.md`) and fix anything it finds.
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
  `cover_letter_CompanyName.tex/.pdf`, `email.md`, `answers.md`, `notes.md`, `ad.md` (the saved ad; `ad.html` when the page needs JavaScript).
- Create folders with `scripts/new_application.sh "CompanyName" "Short-Role" "Exact role title from the ad"`.
- Build PDFs with `scripts/build_pdf.sh path/to/file.tex`.

## applications.csv columns
`id,date_found,company,role,url,source,location_remote,company_stage,fit_score,status,folder,apply_channel,contact,date_drafted,date_sent,next_action,notes`

Status values: `shortlisted` → `cv_ready` → `drafted` → `sent` →
`interview` / `rejected` / `offer` / `skipped` / `closed`.
Only the user moves a row to `sent` (or tells you to), except after you submit a form they
approved ("submit <Company>") or send an email they approved ("send <Company>"): then set
`sent` yourself (step 4 "Save proof" / step 3 "Sending on approval").
If they say they clicked Submit / Send themselves, set `sent` and ask for nothing else.

## Committing
Commit personal changes only inside `data/` (its own repo). Commit to the scaffold repo only
when the user asks to change the pipeline itself, and check the diff contains no personal
data (names, emails, phone numbers, companies applied to).

## Reporting
End every step with a short summary: what was done, file paths, anything that needs the
user's decision (gaps, missing email, questions you could not answer truthfully).
