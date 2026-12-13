# Step 2: Prepare documents (research the company, tailor the CV, write the letter and answers)

Input: a tracker `#`, a shortlist entry, a job URL, a pasted ad or a company name. Output: an
application folder with the parts asked for. This session never opens the browser: forms go to
a helper (`instructions/4_browser_forms.md`), JavaScript-only pages to a `reader` helper
(step 1, "Reading postings").

## 0. Which job, and which parts
- **Do only what was asked.** "Only the CV", "only the answers to these questions", "a cover
  letter for Acme", "prepare documents but don't draft": do those sections (plus section 2, which they
  need) and no others; no draft, no form. Write what was left out in `notes.md`. With no such
  limit, do everything the channel needs. A part the user explicitly declines for this
  application ("no cover letter") is not needed: mark it as declined in `notes.md`.
- **A job already in the tracker** (`python3 scripts/tracker.py show --company "<Company>"`):
  use that row; if it has a `folder`, work in that folder (add the missing parts) instead of
  creating a new one. If it is already `sent` or `rejected` (or further on), tell the user
  before preparing anything.
- **A `board_only` row** is prepared only after the user pastes the ad's text: score it into
  that row as usual (step 1, "Board-only jobs"), which makes it `shortlisted` or `skipped`,
  before tailoring. Without the pasted ad, ask for it and stop.
- **An existing folder:** never delete or overwrite what an earlier run prepared, unless the
  user asks to change that part: add to `notes.md` and `answers.md`, keep a saved `ad.html`.
  If the file for a new part is not there, copy it from `data/templates/`, else `templates/`
  (the CV: from the master in `data/cv/`), name it as the others and fill its `{{…}}` fields.
- **A job not in the tracker** (a link, a pasted ad, a job found by hand): check it as step 1
  does before preparing anything: `tracker.py dedupe --url … --company … --role … --location …`
  (step 1, procedure 1), the hard filters, and a score with the profile's rubric; then
  `tracker.py add` it (step 1, procedure 6). A job the user asked for is not dropped as in a
  search: if `dedupe` says `known` or `duplicate`, don't add it: it is a job already in the
  tracker (above), in the row named. If it says `seen` (the URL is in `data/seen.txt`; company +
  role were not checked), run `python3 scripts/tracker.py dedupe --company "<Company>"
  --role "<Role>" --location "<location>"` again without `--url`, and treat `known` or
  `duplicate` as above; only when it says neither, add the job and continue. A LinkedIn link is
  never opened: take company and title from the user's message and find the posting on the
  employer's site or ATS.
- **A pasted ad:** find the same posting on the employer's site or ATS, for the saved copy and
  the apply channel. If it cannot be found, work from the pasted text, write "ad pasted by the
  candidate, posting not found" in `notes.md`, and ask the user where to apply.
- **A company name only:** list its open jobs (`scripts/ats_jobs.py` when it has a known ATS
  board, else its careers page), propose the ones that fit the profile with a one-line reason
  each, and stop: the user picks before anything is prepared.

## 0b. Can the candidate apply?
Before creating the folder, compare the ad's location, work-mode and eligibility rules (e.g. a
list of countries) with the profile. If the candidate's country or work mode is not eligible
and the profile does not say what to do, ask before tailoring; in an unattended run, don't
prepare the job and list it under "Needs you".

## 1. Create the folder
```bash
scripts/new_application.sh "Company Name" "Short-Role" "Exact role title from the ad"
# → data/applications/YYYY-MM-DD_CompanyName_Short-Role/ with notes.md, email.md, answers.md,
#   cover_letter_CompanyName.tex and CV_<name>_CompanyName.tex (copy of the master)
```
- Company: the name as the company writes it (`&`, accents and spaces are fine). The folder
  and file names use a cleaned form of it (e.g. `Procter & Gamble` → `Procter-Gamble`).
- Short-Role: a short slug for the folder name only.
- Exact role title: the title as written in the ad. It goes into the email subject, the cover
  letter and the CV comment; without it, the slug is used with `-` turned into spaces.
- Your name, email, website, LinkedIn and location come from "Identity & contact" in
  `data/profile/profile.md`. If any are still TODO there, the script says so and leaves
  `{{NAME}}`-style placeholders; ask the user for the values.

Language: write the application in the ad's language when the profile lists that language
as one to apply in ("Pipeline settings"); otherwise in English.

## 2. Fill `notes.md` (do this before writing anything)
- **Job ad snapshot:** ads disappear, so save a copy, but **don't retype the ad** (that
  costs as many output tokens as the ad is long). Never curl a LinkedIn URL (find the ad on the
  company's own site or ATS first, see step 1). Save the page with
  `curl -fsSL "<ad URL>" -o data/applications/<folder>/ad.html`. If curl fails, make sure no
  `ad.html` is left and write "not saved: <reason>" in `notes.md`. Otherwise check it without
  reading it into context: `grep -ciF -- '<word>' data/applications/<folder>/ad.html`, where
  `<word>` is one plain, distinctive word from the role title (letters only, no `&`, quotes or
  dashes). If the count is 0, keep the file and write "ad.html saved, may lack the ad text
  (JavaScript page)" in `notes.md`. In `notes.md`, record the
  URL, the date, and the facts you need (the header lines and keyword map below).
- **Reading the ad and the research pages:** WebFetch with a precise question (what to return,
  which sentences to quote), as in step 1 "Reading postings"; if WebFetch cannot read a
  page, `curl` and `grep`; never the browser, never screenshots.
- **Company research** (1–3 searches; more only when the cover letter or a form question
  needs it): product or services, customers, stage & funding, team size, tools and systems they use (from the ad and the company's own pages),
  recent news, culture/values phrases they repeat, hiring manager name if public.
- **Keyword map:** table of every must-have and nice-to-have term in the ad, in the ad's
  exact wording → where in the CV it's evidenced → status (✅ evidenced / 🟡 adjacent / ❌ gap).
- **Gaps:** every ❌ with a suggestion (address in cover letter, or accept).
- **Apply channel & contact:** email address *as published* (with the source URL), or ATS link.
- **Questions in the ad / form:** as verbatim headings in `answers.md` (section 6), not copied here.

## 3. Tailor the CV (`CV_<name>_CompanyName.tex`)
Skip this section when the channel takes no CV (e.g. a form that
asks only for a personal statement): put the effort into `answers.md` instead.

For the expected style and depth, look at the latest earlier application in
`data/applications/` (if any), not all of them. Change the copied CV with small edits, all in
one go: exact old → new replacements, each checked to match once; never replace the text
between two markers, and don't rewrite the whole file.

ATS rules (keep the master's structure, which already follows them):
- Single column; keep the master CV's own section names; no tables/graphics/icons,
  `glyphtounicode` kept.
- Header file comment: `% Tailored for: <Role>, <Company>`.
- `pdftitle` and the headline under the name: echo the ad's role title / focus where truthful.
- `pdfkeywords`: 15–25 terms from the keyword map (✅ and 🟡 only).
- **Summary:** rewrite for this ad: lead with the 2–3 themes the ad cares most about, use its terms.
- **Experience bullets:** reorder so the most relevant come first; rephrase with the ad's
  vocabulary where it describes the same real thing; prefix key bullets with a bold
  theme label when helpful (e.g. `\textbf{<theme from the ad>:}`); drop or merge irrelevant bullets.
- **Titles, dates, employers:** never change them, except for title variants the profile
  explicitly allows ("Tailoring rules" in `data/profile/profile.md`, e.g. "Founder & Consultant" vs
  "Consultant" for your own company).
- **Projects:** 3–4 most relevant, with longer descriptions for the top 1–2 (from `data/profile/projects.md`).
- **Skills:** reorder categories and items so the ad's must-haves appear first, using the
  ad's spelling (e.g. the exact name of a tool, method or certificate).
- **Section order:** keep the master's opening sections (e.g. Summary → Experience) first; the
  later sections may be reordered so the ones this ad cares about most come earlier.
- Length: the page limit in the profile's "Pipeline settings" (default ≤ 2 pages A4). Every must-have term that the candidate genuinely has must appear at least once in plain text.
- **Truthfulness check:** diff against the master: every new claim must trace to the master,
  `projects.md` or `profile.md`. List anything you're unsure about in `notes.md`.

Build and check:
```bash
scripts/build_pdf.sh data/applications/<folder>/CV_<name>_CompanyName.tex
pdftotext data/applications/<folder>/CV_<name>_CompanyName.pdf - | head -50   # text layer readable?
```
`build_pdf.sh` prints the page count and a text-layer check. Both need poppler (`pdfinfo`,
`pdftotext`); if it prints a WARNING that they're missing, the 2-page limit and the text layer
are **not** checked: tell the user to install poppler (README) rather than reporting the CV as
checked. Look at the PDF once (render page 1 to an image if you can).

## 4. Cover letter (only if the ad asks for one, or the channel is email)
- `cover_letter_CompanyName.tex` from the template; ≤ 1 page, 3–4 short paragraphs:
  1. Why this company/role specifically (one concrete thing from research).
  2. Two or three proofs mapped to their top requirements (with numbers / links).
  3. Address the main gap honestly, or work mode / location / time-zone logistics if relevant.
  4. Short close.
- No clichés ("I am writing to express my interest…", "passionate", "fast-paced").
- Address the hiring manager by name only if published; else "Dear <Company> team".

## 4b. Country-restricted remote roles (US-only, UK-only, one-European-country-only)
Say it up front, briefly and positively, in the email body (and in paragraph 3 of the cover
letter if there is one), adapted to the role. Use the example sentence in the profile's
"Tailoring rules" if there is one; otherwise, for the US, something like:
> I'm based in <country> (<time zone>) and available as a B2B contractor through
> <my company / a contractor platform>, so there's no payroll or visa setup on your side.
> I overlap with US Eastern hours <exact overlap from the profile>.

For a European country, drop the time-zone part and keep the B2B/contractor part.
Use only the hours in `data/profile/profile.md`; never promise more overlap.
In ATS forms, answer "Are you authorized to work in <country>?" / "Do you require
sponsorship?" **truthfully** (for the US: not authorized; no sponsorship needed if hired as
a contractor). If a free-text field exists, add the B2B sentence there. Note the
restriction and how it was handled in `notes.md`.

## 5. Email (`email.md`): when the apply channel is email
Fill the template: To (published address + source), Subject, 120–180 word body (not the
cover letter pasted), attachment list (PDF names); delete the template's `<!-- -->` comments.
If the channel is an ATS form, replace the template text with
"Channel: form, see answers.md" and still prepare a 2–3 sentence version as a LinkedIn note
to the hiring manager.

## 6. Answers (`answers.md`): when the ad or form asks questions
Answer each question verbatim-headed, in the candidate's voice, concrete, within any word limit, using
only true facts. Mark any answer that needs their input with **TODO**. List an optional field
with no source (e.g. pronouns, a profile the candidate doesn't have) as "leave empty (optional,
no source)", so the form helper doesn't return it as a question.
Answer every question the form asks, not only the ad's. Read them as text when that is cheap:
the ATS's public API (Greenhouse:
`https://boards-api.greenhouse.io/v1/boards/<board>/jobs/<id>?questions=true`), or the apply
page saved with `curl` and searched with `grep` (never read a saved page whole). If the form
needs JavaScript, write "form questions not read" in `notes.md`; the form helper returns the
questions it finds without an answer, except optional fields with no source.

## 7. Check, update tracker and report
A part is written only when this run or an earlier one wrote it: an untouched template or
master copy does not count, except that a CV the user asks to send unchanged counts as written,
and its PDF is built. For a declined part (section 0), delete its unwritten template,
never a written file. Is every part the channel needs, declined ones aside, now written?
- **Yes:** first delete the files the channel does not use and no run has written:
  `cover_letter_CompanyName.tex` when section 4 did not apply, the copied CV when the channel
  takes none, `answers.md` when section 6 did not apply. On a form job `email.md` is not a
  needed part: replace an unwritten one with section 5's "Channel: form" line. Then check the
  folder as below.
- **No** (a partial request): delete nothing else, and give both scripts only the files written
  in this run (not `notes.md`) instead of the folder and globs below.

Run both and fix everything they report before calling it ready:
```bash
scripts/check_placeholders.py data/applications/<folder>   # {{…}}, "Your Name", PARAGRAPH n, TODO, comments in email.md
scripts/check_links.py data/applications/<folder>/*.pdf data/applications/<folder>/email.md \
  data/applications/<folder>/answers.md   # redirect/tracking-wrapped links; omit deleted files
```
`check_links.py` runs only on what leaves the computer (PDFs, `email.md`, `answers.md`), not
on `notes.md`. It never reads a PDF: it checks the `.tex` next to it and fails if the PDF is older
than that `.tex` (rebuild with `scripts/build_pdf.sh`).
A `TODO` that needs the candidate's input stays, and goes into the report instead.
Fill `folder`, `apply_channel`, `contact` in `data/applications.csv`:
`python3 scripts/tracker.py set <id> folder=data/applications/<folder> apply_channel=<channel> contact="<contact>"`
Add `status=cv_ready` only when every part the channel needs, declined ones aside, is written
and the row is `shortlisted` or `skipped`; otherwise the status stays as it is.
(find the id with `python3 scripts/tracker.py show --company "<Company>"`; a job that is not
in the tracker yet was added in section 0).
Report: folder path, score, top 3 matched requirements, gaps, parts left out or declined,
anything that needs their decision. When a changed file is already in a Gmail draft or a filled
form, say so, name the old draft as stale, and offer to recreate the draft or refill the form.
