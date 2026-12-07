# Setup inside the session

Read this only when `data/` is missing, when `data/profile/profile.md` still has **TODO** items
the user's request needs, or when step 1 reports that the sources are not set up. The
conversation that talks to the user does this itself; a helper cannot ask the user.
Ask a few questions per message, not a form of thirty.

## 1. Data folder
If `data/` is missing, offer to create it and, on yes, run `scripts/init_data.sh` (with the
user's **private** remote URL as its argument, if they give one). If it fails because git has no
name or email, tell the user the two `git config --global` commands it prints; never set them
yourself.

## 2. Profile
Fill only the TODO items the user's request needs now; the rest can wait. In
`data/profile/profile.md`, ask in this order and write each answer in as given:
1. Name, email, location and time zone, links (website, LinkedIn, others), languages,
   citizenship / work authorisation.
2. Target titles, work mode and where, seniority, engagement (employee / contractor).
3. Hard filters, salary ask and floor (the floor is never disclosed), working hours.
4. Strongest themes, domains, target companies (and their ATS boards if known).
5. "Pipeline settings": the connected Gmail account, the browser for forms.

Then `data/profile/application_answers.md` (standard form answers) and
`data/profile/projects.md`. Write only what the user says; never fill a TODO with a guess.
The "Models" block already has defaults; change it only when the user asks.

## 3. Master CV
`data/cv/` must hold exactly one `CV_<name>.tex`. If the user has a PDF or Word CV, ask them
to put it in `data/cv/`, convert it into `CV_<name>.tex` following the structure of the
example `CV_yourname.tex` (single column, standard section names, `glyphtounicode`), delete the
example, and build it with `scripts/build_pdf.sh data/cv/CV_<name>.tex`. Tell the user to
check the result line by line: it becomes the source of truth. Never add anything the
original does not say.

## 4. Tools
Check `command -v pdflatex pdfinfo pdftotext`. For each one missing, give the install line
from the README ("Setup", step 1); don't install anything yourself. Then say which of these
is not yet available in this session, with the README step that adds it: the Gmail connector
(alert emails, drafts) and the Claude in Chrome extension (forms).

## 5. Sources
Only when `data/profile/sources.md` is missing or has no rows beyond the three standard ones,
and has no `Extra sources: declined` line. Ask for field, location and work mode (if the
profile does not already say). Propose 8–15 sources that fit: national and field-specific
boards, their alert emails, employers' careers pages, feeds. Helpers on the profile's `reader`
model try each once (does it answer? has it a feed? is it alert-email only?) and return one
line per source; this conversation reads no source pages or alert emails (without helpers, do
it yourself). Then write the table in `sources.md` with the user: one row per source, how to
read it, and notes (search terms, what worked). For each alert-email board, add the sender's
notes under "Alert senders" once a `reader` helper has read a real email and returned them in
one line, without personal details. If the user keeps only the standard rows, write the line
`Extra sources: declined` into `sources.md` so setup is not offered again.

## 6. Report
Say what is set up, what is still TODO, and the first thing to try ("Run a job search.").
Commit inside `data/` when the user asks.
