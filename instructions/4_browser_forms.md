# Step 4: Fill web application forms, get approval, submit

Works for company career pages and ATS forms: Greenhouse, Lever, Ashby, Workable,
Teamtailor, Recruitee, Personio, SmartRecruiters. Workday is slow and has many pages; it needs
an account, which the user creates themselves.

## Browser
Use **Claude in Chrome**, in the browser named under "Pipeline settings" in
`data/profile/profile.md` (ideally a separate browser profile). It can upload files
(CV, cover letter). The browser built into Claude Desktop cannot attach files (tested), so don't use it for forms. Never use another browser or profile.

## Rules
- **Submit only after explicit approval** of that specific application (see "Approval" below).
- **Links typed into fields are plain direct URLs** (e.g. `https://example.com/project`),
  never `google.com/url?q=…` or other redirect/tracking wrappers (see CLAUDE.md).
- **No LinkedIn Easy Apply** and no LinkedIn pages at all. If the job is on LinkedIn, apply via
  the company's own site or ATS. If it is Easy Apply only, prepare `answers.md` and the user applies themselves.
- **The user does these themselves:** creating accounts, passwords, sign-in codes, CAPTCHAs. If one
  appears, stop and tell them.
- **Consent boxes** (privacy policy, data processing, keeping the CV for future roles):
  never tick them before approval. List each one's exact wording in the approval request.
  Tick only those they approve. Marketing / newsletter boxes: leave unticked unless they say otherwise.
- **Voluntary EEO / demographic questions:** leave blank or "Prefer not to say".
- **Only enter facts** from `data/profile/application_answers.md`, the tailored CV, and the
  application's `answers.md`. If a required field has no source answer, leave it empty and ask.
- **Salary:** use the salary asks in `data/profile/application_answers.md`. Never enter the floor.
- **Upload** files with the file-upload tool, from the application folder (stage them from
  the user's computer first). Never click the upload button (it opens a file picker).

## Procedure
1. Open the application URL (from `data/applications.csv` / `notes.md`) in a new tab.
2. Upload `CV_<name>_CompanyName.pdf` (and the cover letter, if one exists). Many forms
   auto-fill from the CV: check every auto-filled value (they mangle accented names, dates, titles).
3. Fill all other fields; paste prepared answers from `answers.md`.
4. Read the whole form back (read_page) and take a screenshot of each part.
5. **Ask for approval** (see below), then stop and wait. Leave the tab open.
6. After the approval: re-read the form. If it is unchanged, tick the approved consent boxes,
   click Submit, and wait for the confirmation.
7. **Save proof:** confirmation page text → `data/applications/<folder>/submission.md` (date,
   time, URL, confirmation text, the field values sent). Set `data/applications.csv`
   `status=sent`, `date_sent=today`, and `next_action` = "follow up in 7 days if no reply".
8. If the form expired or reset, fill it again and ask again.

## Approval request (message to the user)
```
Ready to submit: <Company> – <Role>
URL: <form URL>
Files: CV_<name>_<Company>.pdf (<size>)[, cover letter]
Fields:
 • Full name: …
 • Email: … • Phone: …
 • <question>: <answer>   (every field, free text in full)
Consent boxes (not ticked yet):
 • "<exact wording>": tick? (required / optional)
Screenshot(s): attached
Reply "submit <Company>" to send, or tell me what to change, or "skip <Company>".
```
