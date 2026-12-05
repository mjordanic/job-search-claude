# Step 2: Research the company and tailor the application

Input: a shortlist entry or a job URL. Output: a complete application folder.

## 1. Create the folder
```bash
scripts/new_application.sh "CompanyName" "Short-Role"
# → data/applications/YYYY-MM-DD_CompanyName_Short-Role/ with notes.md, email.md, answers.md,
#   cover_letter_CompanyName.tex and CV_<name>_CompanyName.tex (copy of the master)
```

## 2. Fill `notes.md` (do this before writing anything)
- **Job ad snapshot:** paste the full ad text (ads disappear) + URL + date.
- **Company research** (4–8 searches/fetches): product, customers, stage & funding, team
  size, tech stack (from ad, engineering blog, GitHub), recent news, culture/values phrases
  they repeat, hiring manager name if public.
- **Keyword map:** table of every must-have and nice-to-have term in the ad, in the ad's
  exact wording → where in the CV it's evidenced → status (✅ evidenced / 🟡 adjacent / ❌ gap).
- **Gaps:** every ❌ with a suggestion (address in cover letter, or accept).
- **Apply channel & contact:** email address *as published* (with the source URL), or ATS link.
- **Questions in the ad:** list them verbatim.

## 3. Tailor the CV (`CV_<name>_CompanyName.tex`)
Look at earlier applications in `data/applications/` (if any) for the expected style and depth.

ATS rules (keep the master's structure, which already follows them):
- Single column, standard section names (Summary, Professional Experience, Selected Projects,
  Education, Selected Publications, Skills), no tables/graphics/icons, `glyphtounicode` kept.
- Header file comment: `% Tailored for: <Role>, <Company>`.
- `pdftitle` and the headline under the name: echo the ad's role title / focus where truthful.
- `pdfkeywords`: 15–25 terms from the keyword map (✅ and 🟡 only).
- **Summary:** rewrite for this ad: lead with the 2–3 themes the ad cares most about, use its terms.
- **Experience bullets:** reorder so the most relevant come first; rephrase with the ad's
  vocabulary where it describes the same real thing; prefix key bullets with a bold
  theme label when helpful (e.g. `\textbf{Agentic systems:}`); drop or merge irrelevant bullets.
- **Titles, dates, employers:** never change them, except for title variants the profile
  explicitly allows ("Tailoring rules" in `data/profile/profile.md`, e.g. "Founder & ML
  Engineer" vs "ML Engineer" for your own company).
- **Projects:** 3–4 most relevant, with longer descriptions for the top 1–2 (from `data/profile/projects.md`).
- **Skills:** reorder categories and items so the ad's must-haves appear first, using the
  ad's spelling (e.g. "PyTorch", "LLMOps", "RAG").
- **Section order:** keep Summary → Experience first; Projects, Publications, Skills and
  Education may be reordered (e.g. Publications higher for research roles, Skills before
  Education for engineering roles).
- Length: ≤ 2 pages A4. Every must-have term that the candidate genuinely has must appear at least once in plain text.
- **Truthfulness check:** diff against the master: every new claim must trace to the master,
  `projects.md` or `profile.md`. List anything you're unsure about in `notes.md`.

Build and check:
```bash
scripts/build_pdf.sh data/applications/<folder>/CV_<name>_CompanyName.tex
pdftotext data/applications/<folder>/CV_<name>_CompanyName.pdf - | head -50   # text layer readable?
```
Check page count (`pdfinfo`), and look at the PDF once (render page 1 to an image if you can).

## 4. Cover letter (only if the ad asks for one, or the channel is email)
- `cover_letter_CompanyName.tex` from the template; ≤ 1 page, 3–4 short paragraphs:
  1. Why this company/role specifically (one concrete thing from research).
  2. Two or three proofs mapped to their top requirements (with numbers / links).
  3. Address the main gap honestly, or remote/time-zone logistics if relevant.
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
cover letter pasted), attachment list (PDF names). If the channel is an ATS form, write
"Channel: form, see answers.md" and still prepare a 2–3 sentence version as a LinkedIn note
to the hiring manager.

## 6. Answers (`answers.md`): when the ad or form asks questions
Answer each question verbatim-headed, in the candidate's voice, concrete, within any word limit, using
only true facts. Mark any answer that needs their input with **TODO**.

## 7. Update tracker and report
Set status `cv_ready` in `data/applications.csv`, fill `folder`, `apply_channel`, `contact`.
Report: folder path, score, top 3 matched requirements, gaps, anything that needs their decision.
