#!/usr/bin/env bash
# Regression tests for scripts/. Synthetic data only; everything runs in a temporary copy of
# the scaffold, so your own data/ is never read or touched.
# Usage: tests/run_tests.sh        (needs bash, git, python3; pdflatex is optional)
set -uo pipefail

REPO="$(cd "$(dirname "$0")/.." && pwd)"
WORK="$(mktemp -d)"
trap 'rm -rf "$WORK"' EXIT
PASS=0
FAIL=0

ok()   { PASS=$((PASS + 1)); echo "ok   - $1"; }
fail() { FAIL=$((FAIL + 1)); echo "FAIL - $1"; }
check() { local name="$1"; shift; if "$@" >/dev/null 2>&1; then ok "$name"; else fail "$name"; fi; }
contains()     { grep -qF -- "$2" "$1"; }
not_contains() { ! grep -qF -- "$2" "$1"; }
exits()        { local want="$1"; shift; "$@" >/dev/null 2>&1; [ $? -eq "$want" ]; }  # exits N cmd...
fails()        { ! "$@" >/dev/null 2>&1; }
prints()       { local want="$1" out; shift; out="$("$@" 2>/dev/null)"; grep -qF -- "$want" <<< "$out"; }  # prints TEXT cmd...
not_prints()   { local want="$1" out; shift; out="$("$@" 2>/dev/null)"; ! grep -qF -- "$want" <<< "$out"; }
count()        { find "$1" -mindepth 1 -maxdepth 1 | wc -l; }
from_root()    { (cd / && "$@"); }

# a fresh copy of the scaffold (scripts, templates, data-template) in $WORK/<name>
scaffold() {
  local dir="$WORK/$1"
  mkdir -p "$dir"
  cp -R "$REPO/scripts" "$REPO/templates" "$REPO/data-template" "$dir/"
  echo "$dir"
}

# git identity for the test repos only
export GIT_AUTHOR_NAME="Test User" GIT_AUTHOR_EMAIL="test@example.com"
export GIT_COMMITTER_NAME="Test User" GIT_COMMITTER_EMAIL="test@example.com"

# ------------------------------------------------------------------ init_data.sh
S="$(scaffold main)"
OUT="$("$S/scripts/init_data.sh" git@example.org:test/data.git 2>&1)"
check "init_data: creates data/" test -d "$S/data/.git"
check "init_data: branch is main (E6)" test "$(git -C "$S/data" symbolic-ref --short HEAD)" = main
check "init_data: printed push command matches the branch (E6)" grep -q "git push -u origin main" <<< "$OUT"
check "init_data: remote set" test "$(git -C "$S/data" remote get-url origin)" = git@example.org:test/data.git
check "init_data: no temp folder left" test -z "$(find "$S" -maxdepth 1 -name '.init_data.*')"
check "init_data: refuses to overwrite data/" fails "$S/scripts/init_data.sh"

NOID="$(scaffold noidentity)"
check "init_data: fails without a git identity" fails env -u GIT_AUTHOR_NAME -u GIT_AUTHOR_EMAIL \
  -u GIT_COMMITTER_NAME -u GIT_COMMITTER_EMAIL HOME="$WORK" GIT_CONFIG_GLOBAL=/dev/null \
  GIT_CONFIG_NOSYSTEM=1 GIT_CONFIG_COUNT=1 GIT_CONFIG_KEY_0=user.useConfigOnly GIT_CONFIG_VALUE_0=true \
  "$NOID/scripts/init_data.sh"
check "init_data: a failed run leaves no data/ behind (E6)" test ! -e "$NOID/data"
check "init_data: a failed run leaves no temp folder" test -z "$(find "$NOID" -maxdepth 1 -name '.init_data.*')"

# ------------------------------------------------------------------ new_application.sh
# synthetic identity in the profile
python3 - "$S/data/profile/profile.md" <<'EOF'
import sys
p = sys.argv[1]
s = open(p, encoding="utf-8").read()
for old, new in [
    ("- Name: **TODO**", "- Name: Test Q_Person"),
    ("- Email (used on the CV and in applications): **TODO**",
     "- Email (used on the CV and in applications): test_person@example.org"),
    ("- Website / portfolio: **TODO**", "- Website / portfolio: https://test.example.org/"),
    ("- LinkedIn: **TODO**", "- LinkedIn: https://www.linkedin.com/in/test-person/"),
    ("- Location: **TODO** city, country (time zone)", "- Location: Springfield, Exampleland (UTC)"),
]:
    assert old in s, old
    s = s.replace(old, new, 1)
open(p, "w", encoding="utf-8").write(s)
EOF
NEW="$S/scripts/new_application.sh"
TODAY="$(date +%F)"

A="$("$NEW" "Procter & Gamble" "Senior-AI-Engineer" "Senior AI Engineer (R&D)" 2>/dev/null)"
check "new_application: & company gets a clean folder name" test "$A" = "$S/data/applications/${TODAY}_Procter-Gamble_Senior-AI-Engineer"
check "new_application: & kept literally in email.md (E1)" contains "$A/email.md" "Dear Procter & Gamble team"
check "new_application: no corrupted & substitution (E1)" not_contains "$A/email.md" "{{COMPANY}}"
check "new_application: exact role title from 3rd argument (G4)" contains "$A/email.md" "Application: Senior AI Engineer (R&D) | Test Q_Person"
check "new_application: attachment uses the file-name form" contains "$A/email.md" "CV_yourname_Procter-Gamble.pdf"
check "new_application: & escaped in .tex" contains "$A/cover_letter_Procter-Gamble.tex" 'Dear Procter \& Gamble team'
check "new_application: name escaped in .tex" contains "$A/cover_letter_Procter-Gamble.tex" 'Test Q\_Person'
check "new_application: email from profile (G1)" contains "$A/email.md" "test_person@example.org · https://www.linkedin.com/in/test-person/"
check "new_application: website from profile (G1)" contains "$A/cover_letter_Procter-Gamble.tex" '\href{https://test.example.org/}{test.example.org}'
check "new_application: location from profile (G1)" contains "$A/cover_letter_Procter-Gamble.tex" 'Springfield, Exampleland \textbar{}'
check "new_application: tailored CV copied" contains "$A/CV_yourname_Procter-Gamble.tex" "% Tailored for: Senior AI Engineer (R&D), Procter & Gamble"
check "new_application: draft id field in notes.md (G3)" contains "$A/notes.md" "- Gmail draft id:"

B="$("$NEW" "Acme Labs" "ML-Engineer" 2>/dev/null)"
check "new_application: spaces become - on every platform (E3)" test "$B" = "$S/data/applications/${TODAY}_Acme-Labs_ML-Engineer"
check "new_application: default role title from the slug" contains "$B/email.md" "Application: ML Engineer |"

C="$("$NEW" "A|B Co" "Data Scientist" 2>/dev/null)"
check "new_application: | in a name works (E2)" test "$C" = "$S/data/applications/${TODAY}_AB-Co_Data-Scientist"
check "new_application: | kept literally (E2)" contains "$C/email.md" "Dear A|B Co team"

BEFORE="$(count "$S/data/applications")"
check "new_application: rejects a name with no usable characters" fails "$NEW" "!!!" "Role"
check "new_application: a failed run leaves nothing behind (E2)" test "$(count "$S/data/applications")" -eq "$BEFORE"
check "new_application: refuses an existing folder" fails "$NEW" "Acme Labs" "ML-Engineer"

if command -v pdflatex >/dev/null 2>&1; then
  check "cover letter with & and _ compiles" pdflatex -interaction=nonstopmode -halt-on-error \
    -output-directory "$WORK" "$A/cover_letter_Procter-Gamble.tex"
else
  echo "skip - pdflatex not installed: cover letter compile test"
fi

# ------------------------------------------------------------------ check_placeholders.py
PH="$S/scripts/check_placeholders.py"
check "check_placeholders: fresh folder fails (G1)" exits 1 "$PH" "$A"
check "check_placeholders: flags unfilled identity" prints "{{NAME}}" "$PH" "$S/templates/email.md"
DONE="$WORK/email_done.md"
printf '**To:** jobs@acme.example.org\n**Subject:** Application: ML Engineer | Test Person\n\nDear Acme team,\nShort body.\n' > "$DONE"
check "check_placeholders: finished email passes" "$PH" "$DONE"
check "check_placeholders: missing path is an error" exits 2 "$PH" /nonexistent/x

# ------------------------------------------------------------------ check_links.py
CL="$S/scripts/check_links.py"
links() { printf '%s\n' "$1" > "$WORK/links.md"; "$CL" "$WORK/links.md" >/dev/null 2>&1; echo $?; }
check "check_links: google redirect flagged" test "$(links 'https://www.google.com/url?q=https://a.example.org&ust=1')" = 1
check "check_links: source=gmail flagged" test "$(links 'https://a.example.org/?source=gmail')" = 1
check "check_links: t.co flagged" test "$(links 'see https://t.co/abc123')" = 1
check "check_links: utm flagged" test "$(links 'https://a.example.org/?utm_source=x')" = 1
check "check_links: plain link passes" test "$(links 'https://github.com/example/repo')" = 0
check "check_links: microsoft.co/ not flagged" test "$(links 'https://microsoft.co/careers')" = 0
check "check_links: the word click. not flagged" test "$(links 'Just click. Then wait.')" = 0
check "check_links: missing path is an error (E5)" exits 2 "$CL" /nonexistent/x
check "check_links: default paths do not depend on the working directory (E5)" \
  from_root "$CL"
# a PDF is never read: its .tex (same path) is checked, and the PDF must not be older
mkdir -p "$WORK/pdfs"
printf '\\href{https://github.com/example/repo}{repo}\n' > "$WORK/pdfs/ok.tex"
printf '\\href{https://www.google.com/url?q=https://a.example.org&ust=1}{repo}\n' > "$WORK/pdfs/wrapped.tex"
echo 'not really a pdf' > "$WORK/pdfs/ok.pdf"; cp "$WORK/pdfs/ok.pdf" "$WORK/pdfs/wrapped.pdf"
echo 'no tex' > "$WORK/pdfs/orphan.pdf"
touch -t 202001010000 "$WORK/pdfs/ok.tex" "$WORK/pdfs/wrapped.tex"   # PDFs are newer: fine
check "check_links: PDF with clean .tex passes" exits 0 "$CL" "$WORK/pdfs/ok.pdf"
check "check_links: PDF whose .tex has a wrapped link is flagged" exits 1 "$CL" "$WORK/pdfs/wrapped.pdf"
check "check_links: PDF without its .tex is an error" exits 2 "$CL" "$WORK/pdfs/orphan.pdf"
touch -t 209901010000 "$WORK/pdfs/ok.tex"   # .tex edited after the PDF was built
check "check_links: PDF older than its .tex is an error" exits 2 "$CL" "$WORK/pdfs/ok.pdf"
check "check_links: PDF and its .tex in a folder report a link once" \
  test "$("$CL" "$WORK/pdfs/wrapped.pdf" "$WORK/pdfs/wrapped.tex" 2>&1 | grep -c 'google.com/url')" = 1

# ------------------------------------------------------------------ alert_emails.py
AE="$S/scripts/alert_emails.py"
INB="$S/data/alerts/inbox.csv"
check "alerts: ran-today fails before 1b ever ran" exits 1 "$AE" ran-today
check "alerts: ran-today says never before the first run" prints "last run: never" "$AE" ran-today
check "alerts: mark-run succeeds" "$AE" mark-run
check "alerts: ran-today passes after mark-run" prints "ran today" "$AE" ran-today
echo 2020-01-01 > "$S/data/alerts/last_run.txt"
check "alerts: ran-today fails on an older run date" exits 1 "$AE" ran-today
check "alerts: ran-today names the older run date" prints "last run: 2020-01-01" "$AE" ran-today
rm "$S/data/alerts/last_run.txt"
: > "$WORK/empty.jsonl"
check "alerts: email with no jobs is recorded, exit 0 (E9)" "$AE" ingest "$WORK/empty.jsonl" --source linkedin --message-id msg-empty
check "alerts: that email now reports seen (E9)" "$AE" seen msg-empty
check "alerts: no jobs and no message id is an error" fails "$AE" ingest "$WORK/empty.jsonl" --source linkedin
check "alerts: ingest needs --source" fails "$AE" ingest "$WORK/empty.jsonl" --message-id msg-nosource

J="$WORK/msg-1.jsonl"
cat > "$J" <<'EOF'
{"job_id": "1234567890", "title": "ML Engineer", "company": "Acme", "location": "Germany (Remote)", "easy_apply": false}
{"title": "No id here", "company": "", "location": "Remote"}
not json
{"job_id": "1234567891", "title": "Data Scientist", "company": "Example Co", "location": "Springfield (On-site)"}
EOF
check "alerts: bad JSONL lines give exit 1 (E9)" exits 1 "$AE" ingest "$J" --source linkedin --message-id msg-1 --query "ml engineer"
check "alerts: valid lines saved despite bad ones (E9)" prints "Acme" "$AE" show
check "alerts: --query stored" grep -q "ml engineer" "$INB"
check "alerts: message not recorded while lines are bad (E9)" fails "$AE" seen msg-1
grep -v -e 'No id here' -e 'not json' "$J" > "$J.fixed" && mv "$J.fixed" "$J"
check "alerts: rerun after fixing succeeds" "$AE" ingest "$J" --source linkedin --message-id msg-1
check "alerts: rerun does not duplicate jobs" test "$(grep -c '^linkedin:1234567890,' "$INB")" -eq 1
check "alerts: message recorded after the fix" "$AE" seen msg-1
check "alerts: LinkedIn id gives a clean board link" grep -qF "https://www.linkedin.com/jobs/view/1234567890/" "$INB"
check "alerts: ingest does not judge location (Claude sets filtered)" prints "Example Co" "$AE" show new
check "alerts: set accepts filtered with a reason" "$AE" set linkedin:1234567891 status=filtered notes="on-site, not in a target city"
check "alerts: filtered row shown" prints "Example Co" "$AE" show filtered
check "alerts: set rejects unknown status (E9)" fails "$AE" set linkedin:1234567890 status=resolvd
check "alerts: set rejects unknown field" fails "$AE" set linkedin:1234567890 colour=red
check "alerts: set cannot change the source" fails "$AE" set linkedin:1234567890 source=wellfound
check "alerts: set accepts a valid status" "$AE" set linkedin:1234567890 status=resolved external_url=https://jobs.example.org/1
check "alerts: resolved row shown" prints "jobs.example.org/1" "$AE" show resolved
"$AE" set linkedin:1234567890 notes="hard filter: clearance required" >/dev/null 2>&1
check "alerts: show carries a resolved row's hard-filter note" prints "hard filter: clearance required" "$AE" show resolved
check "alerts: unpaired --message-id is an error, not ignored (E9)" fails "$AE" ingest "$J" --source linkedin --message-id

# a board whose email shows no job ids (e.g. Wellfound): key from company + title
W="$WORK/msg-2.jsonl"
cat > "$W" <<'EOF'
{"title": "Founding AI Engineer", "company": "Example Labs", "location": "Remote", "query": "machine learning"}
{"title": "Founding AI Engineer", "company": "Example Labs", "location": "Remote", "query": "data science"}
{"title": "Data Analyst", "company": "Gamma Co", "location": "Berlin"}
{"job_id": "has space", "title": "X", "company": "Y"}
EOF
check "alerts: job_id with a space is a bad line" exits 1 "$AE" ingest "$W" --source Wellfound --message-id msg-2
grep -v 'has space' "$W" > "$W.fixed" && mv "$W.fixed" "$W"
check "alerts: no job_id needed when company + title are there" "$AE" ingest "$W" --source Wellfound --message-id msg-2
check "alerts: source name normalised, key from company + title" grep -q '^wellfound:example-labs-founding-ai-engineer,wellfound,' "$INB"
check "alerts: same company + title twice in one email both kept" grep -q '^wellfound:example-labs-founding-ai-engineer-2,' "$INB"
check "alerts: in-email repeat is new with a note naming the earlier row" \
  prints "same company + title as inbox row wellfound:example-labs-founding-ai-engineer (new, Remote): same job?" "$AE" pending
check "alerts: rerun after a bad line adds no repeats" test "$(grep -c '^wellfound:example-labs-founding-ai-engineer' "$INB")" -eq 2
check "alerts: per-line query stored" grep -q "machine learning" "$INB"
check "alerts: no board link without a board id (never one from the email)" \
  test "$(grep '^wellfound:gamma-co-data-analyst,' "$INB" | cut -d, -f10)" = ""
check "alerts: board_only status accepted" "$AE" set wellfound:gamma-co-data-analyst status=board_only
check "alerts: pending lists the source key" prints "wellfound:example-labs-founding-ai-engineer" "$AE" pending
check "alerts: set filtered on a no-id job" "$AE" set wellfound:gamma-co-data-analyst status=filtered notes="Berlin on-site"
echo '{"title": "Data Analyst", "company": "Gamma Co", "location": "Remote"}' > "$WORK/msg-4.jsonl"
check "alerts: repeat in a later email is not dropped" "$AE" ingest "$WORK/msg-4.jsonl" --source wellfound --message-id msg-4
check "alerts: later repeat gets its own key and a note with status and location" \
  prints "wellfound:gamma-co-data-analyst-2"$'\t'"Gamma Co"$'\t'"Data Analyst"$'\t'"Remote"$'\t'"easy_apply=no"$'\t'"same company + title as inbox row wellfound:gamma-co-data-analyst (filtered, Berlin): same job?" "$AE" pending
check "alerts: the repeat can be set by its key" "$AE" set wellfound:gamma-co-data-analyst-2 status=skipped
echo '{"job_id": "1234567890", "title": "ML Engineer", "company": "Acme", "location": "Germany (Remote)"}' > "$WORK/msg-5.jsonl"
check "alerts: repeated board id in a later email ingests fine" "$AE" ingest "$WORK/msg-5.jsonl" --source linkedin --message-id msg-5
check "alerts: repeated board id still deduplicated" test "$(grep -c '^linkedin:1234567890' "$INB")" -eq 1
printf '%s\n' '{"title": "Μηχανικός", "company": "Εταιρεία"}' '{"title": "Αναλυτής", "company": "Άλλη"}' > "$WORK/msg-6.jsonl"
check "alerts: non-Latin company + title ingest" "$AE" ingest "$WORK/msg-6.jsonl" --source stepstone --message-id msg-6
check "alerts: non-Latin jobs get distinct, non-empty keys" \
  test "$(grep '^stepstone:[^,]' "$INB" | cut -d, -f1 | sort -u | wc -l)" -eq 2
echo '{"title": "!!", "company": "--"}' > "$WORK/msg-7.jsonl"
check "alerts: company + title without letters is a bad line" exits 1 "$AE" ingest "$WORK/msg-7.jsonl" --source stepstone --message-id msg-7

# company + title already in applications.csv: flagged for Claude, never skipped by the script
printf '%s\n' 'id,date_found,company,role,url,source,location_remote,company_stage,fit_score,status,folder,apply_channel,contact,date_drafted,date_sent,next_action,notes' \
  '7,2020-01-02,Delta Co,Platform Engineer,https://jobs.example.org/delta/7,web,,,70,shortlisted,,,,,,,' \
  "8,$TODAY,Epsilon,ML Engineer,https://jobs.example.org/eps/8,web,,,80,drafted,,,,,,," \
  "9,$TODAY,Zeta,Data Scientist,https://jobs.example.org/zeta/9,web,Berlin on-site,,,skipped,,,,,,,on-site" > "$WORK/apps.csv"
cp "$S/data/applications.csv" "$WORK/apps.bak" 2>/dev/null || : > "$WORK/apps.bak"
cp "$WORK/apps.csv" "$S/data/applications.csv"
echo '{"title": "Platform Engineer", "company": "Delta Co", "location": "Remote"}' > "$WORK/msg-3.jsonl"
check "alerts: tracker match ingests fine" "$AE" ingest "$WORK/msg-3.jsonl" --source wellfound --message-id msg-3
check "alerts: tracker match stays new" prints "Delta Co" "$AE" show new
check "alerts: tracker match noted with the row id" grep -q "applications.csv id 7" "$INB"
printf '%s\n' '{"title": "ml engineer!", "company": "EPSILON", "location": "Remote"}' \
  '{"title": "Data Scientist", "company": "Zeta", "location": "Remote, EU"}' \
  '{"title": "Data Scientist", "company": "Zeta", "location": "Berlin, on-site"}' \
  '{"title": "BI Analyst", "company": "Eta", "location": "Remote", "drop_reason": "BI title"}' > "$WORK/msg-8.jsonl"
check "alerts: ingest with recent tracker matches" "$AE" ingest "$WORK/msg-8.jsonl" --source wellfound --message-id msg-8
check "alerts: recent tracker match is skipped, naming the row" \
  grep -q "^wellfound:epsilon-ml-engineer,.*,skipped,\"same as tracker #8 (drafted, $TODAY)" "$INB"
check "alerts: skipped row, other location stays new with a note" \
  grep -q "^wellfound:zeta-data-scientist,.*,new,\"same company + title as applications.csv id 9" "$INB"
check "alerts: skipped row, same location is a duplicate" \
  grep -q "^wellfound:zeta-data-scientist-2,.*,skipped,\"same as tracker #9" "$INB"
check "alerts: reader's drop_reason is a note, job stays new" \
  grep -q "^wellfound:eta-bi-analyst,.*,new,reader suggests filtered: BI title" "$INB"
cp "$WORK/apps.bak" "$S/data/applications.csv"

# an inbox from before the rename (data/linkedin/, linkedin_job_id column) is moved and upgraded
L="$(scaffold legacy)"
mkdir -p "$L/data/linkedin"
printf '%s\n' 'linkedin_job_id,alert_date,alert_message_id,alert_query,title,company,location,remote_scope,easy_apply,actively_recruiting,linkedin_url,external_url,apply_channel,status,notes' \
  '555,2026-01-01,m-old,q,Analyst,Old Co,Remote,eu,yes,no,https://www.linkedin.com/jobs/view/555/,,,linkedin_only,' > "$L/data/linkedin/inbox.csv"
echo m-old > "$L/data/linkedin/processed_messages.txt"
check "alerts: legacy inbox moved to data/alerts" sh -c '"$1" seen m-old && test -d "$2/data/alerts" && ! test -e "$2/data/linkedin"' _ "$L/scripts/alert_emails.py" "$L"
check "alerts: legacy row upgraded (key, board link, board_only)" prints "linkedin:555" "$L/scripts/alert_emails.py" show board_only
check "alerts: legacy row can be set by its new key" "$L/scripts/alert_emails.py" set linkedin:555 status=filtered
check "alerts: legacy file rewritten with the new header" test "$(head -n 1 "$L/data/alerts/inbox.csv" | cut -d, -f1-2)" = "job_id,source"
L2="$(scaffold legacy2)"
mkdir -p "$L2/data/linkedin" "$L2/data/alerts/incoming"
echo m-old > "$L2/data/linkedin/processed_messages.txt"
check "alerts: old and new inbox both present is an error naming both" \
  prints "data/linkedin" sh -c '"$1" pending 2>&1; test $? -ne 0' _ "$L2/scripts/alert_emails.py"
check "alerts: old inbox left in place when both exist" test -f "$L2/data/linkedin/processed_messages.txt"

# ------------------------------------------------------------------ tracker.py
FX="$REPO/tests/fixtures"
TR="$S/scripts/tracker.py"
CSV="$S/data/applications.csv"
# the fields a search must give for a job it opened
OPENED=(reasoning=fits "requirements=Python; SQL" "salary=not stated" "eligibility=B2B ok")
check "tracker: add a row" "$TR" add "${OPENED[@]}" company=Acme "role=Senior AI Engineer" status=shortlisted \
  url=https://job-boards.greenhouse.io/acme/jobs/1001 fit_score=80 "notes=remote, EU; B2B ok"
check "tracker: first id is 1, date_found filled" prints "date_found: $TODAY" "$TR" show 1
check "tracker: comma in a value survives the CSV" prints "notes: remote, EU; B2B ok" "$TR" show 1
check "tracker: add refuses the same URL (www., trailing /, utm_ ignored)" exits 1 "$TR" add "${OPENED[@]}" company=Other \
  role=Other status=shortlisted "url=https://www.job-boards.greenhouse.io/acme/jobs/1001/?utm_source=x"
check "tracker: add refuses an unknown status" fails "$TR" add "${OPENED[@]}" company=B role=C status=sent_maybe
check "tracker: add refuses an unknown field" fails "$TR" add "${OPENED[@]}" company=B role=C status=skipped colour=red
check "tracker: add requires company, role, status" fails "$TR" add "${OPENED[@]}" company=B status=skipped
check "tracker: second id is 2" "$TR" add --list-line reasoning=junior "company=Example Co" role=Analyst status=skipped "notes=junior"
check "tracker: add with an empty id= gets the next id" prints "added id 3:" "$TR" add --list-line reasoning=off id= company=Gamma role=Tester \
  status=skipped url=https://gamma.example.org/jobs/1
check "tracker: set updates fields" "$TR" set 1 status=cv_ready folder=data/applications/x
check "tracker: set result stored" prints "status: cv_ready" "$TR" show 1
check "tracker: set refuses an unknown id" fails "$TR" set 99 status=sent
check "tracker: set refuses an unknown status" fails "$TR" set 1 status=done
check "tracker: set cannot change the id" fails "$TR" set 1 id=7
check "tracker: show filters by status" prints "Example Co" "$TR" show --status skipped
check "tracker: show --status hides other rows" not_prints "Acme" "$TR" show --status skipped
check "tracker: header unchanged" test "$(head -n 1 "$CSV")" = "$(head -n 1 "$S/data-template/applications.csv")"
check "tracker: dedupe --url known exits 1" exits 1 "$TR" dedupe --url http://job-boards.greenhouse.io/acme/jobs/1001#apply
check "tracker: dedupe --url new exits 0" "$TR" dedupe --url https://job-boards.greenhouse.io/acme/jobs/1002
check "tracker: dedupe --company needs --role" fails "$TR" dedupe --company Acme
"$S/scripts/ats_jobs.py" greenhouse:acme --from-dir "$FX" > "$WORK/candidates.jsonl" 2>/dev/null
"$TR" dedupe "$WORK/candidates.jsonl" > "$WORK/new.jsonl" 2>/dev/null
check "tracker: dedupe drops the known job" not_contains "$WORK/new.jsonl" "jobs/1001"
check "tracker: dedupe keeps the new jobs" test "$(wc -l < "$WORK/new.jsonl")" -eq 3
check "tracker: dedupe reads stdin and drops repeats" test "$(cat "$WORK/new.jsonl" "$WORK/new.jsonl" | "$TR" dedupe 2>/dev/null | wc -l)" -eq 3
check "tracker: dedupe flags a bad line" exits 1 "$TR" dedupe <<< "not json"
check "tracker: dedupe stderr counts" prints "3 new, 1 already in the tracker, 0 seen before, 0 repeated" \
  sh -c '"$1" dedupe "$2" 2>&1 >/dev/null' _ "$TR" "$WORK/candidates.jsonl"
printf '%s\n' '{"company": "Acme", "role": "Software Engineer", "url": "https://job-boards.greenhouse.io/acme/jobs/1"}' \
  '{"company": "Acme", "role": "Software Engineer", "url": "https://job-boards.greenhouse.io/acme/jobs/2"}' > "$WORK/same_title.jsonl"
check "tracker: dedupe keeps same-title postings with different URLs" \
  test "$("$TR" dedupe "$WORK/same_title.jsonl" 2>/dev/null | wc -l)" -eq 2
# company + role (case and punctuation ignored) of a row found in the last 183 days: a duplicate
"$TR" set 2 "reasoning=US only" location_remote="US remote" >/dev/null 2>&1
printf '%s\n' '{"company": "EXAMPLE CO", "role": "analyst", "url": "https://example.org/careers/analyst-eu"}' > "$WORK/similar.jsonl"
check "tracker: dedupe drops a recent company + role match" test "$("$TR" dedupe "$WORK/similar.jsonl" 2>/dev/null | wc -l)" -eq 0
check "tracker: dedupe names the recent row it duplicates" prints "same as tracker #2 (skipped, $TODAY)" \
  sh -c '"$1" dedupe "$2" 2>&1 >/dev/null' _ "$TR" "$WORK/similar.jsonl"
check "tracker: dedupe counts duplicates" prints "1 duplicate(s) of a recent tracker row" \
  sh -c '"$1" dedupe "$2" 2>&1 >/dev/null' _ "$TR" "$WORK/similar.jsonl"
# exception: the row was skipped and the new posting is somewhere else
printf '%s\n' '{"company": "Example Co", "role": "Analyst", "location": "Remote, EU", "url": "https://example.org/careers/analyst-eu"}' > "$WORK/elsewhere.jsonl"
check "tracker: dedupe keeps a skipped row's job in another location" test "$("$TR" dedupe "$WORK/elsewhere.jsonl" 2>/dev/null | wc -l)" -eq 1
check "tracker: dedupe notes the skipped row" prints '"known": "id 2 skipped: US only; junior"' "$TR" dedupe "$WORK/elsewhere.jsonl"
printf '%s\n' '{"company": "Example Co", "role": "Analyst", "location": "us remote", "url": "https://example.org/careers/analyst-us"}' > "$WORK/sameplace.jsonl"
check "tracker: dedupe drops a skipped row's job in the same location" test "$("$TR" dedupe "$WORK/sameplace.jsonl" 2>/dev/null | wc -l)" -eq 0
check "tracker: dedupe --url: a recent company + role match exits 1" exits 1 "$TR" dedupe \
  --url https://acme.example.org/careers/senior-ai-engineer --company Acme --role "Senior AI Engineer"
check "tracker: dedupe --url names the row it duplicates" prints "duplicate: same as tracker #1 (cv_ready, $TODAY)" "$TR" dedupe \
  --url https://acme.example.org/careers/senior-ai-engineer --company Acme --role "Senior AI Engineer"
check "tracker: dedupe --url --location: skipped row, other location is new" prints "same company + role as id 2" "$TR" dedupe \
  --url https://example.org/careers/analyst-eu --company "Example Co" --role Analyst --location "Remote, EU"
check "tracker: dedupe --url: shortlisted row, other location is still a duplicate" exits 1 "$TR" dedupe \
  --url https://acme.example.org/careers/senior-ai-engineer --company Acme --role "Senior AI Engineer" --location Berlin
# an older row is not a duplicate: the job stays, with a note naming it
"$TR" add --list-line reasoning=off company=Initech "role=Data Engineer" status=skipped date_found=2020-01-01 url=https://initech.example.org/1 >/dev/null 2>&1
printf '%s\n' '{"company": "Initech", "role": "Data Engineer", "url": "https://initech.example.org/2"}' > "$WORK/old.jsonl"
check "tracker: dedupe keeps a match with a row older than 183 days" test "$("$TR" dedupe "$WORK/old.jsonl" 2>/dev/null | wc -l)" -eq 1
check "tracker: dedupe notes the older row" prints '"known": "id ' "$TR" dedupe "$WORK/old.jsonl"
check "tracker: dedupe --url: older row match is new, named" prints "new; same company + role as id" "$TR" dedupe \
  --url https://initech.example.org/2 --company Initech --role "Data Engineer"
check "tracker: add accepts a company + role match with another URL" "$TR" add --list-line reasoning=off company=ACME \
  "role=senior ai-engineer" status=skipped url=https://acme.example.org/careers/senior-ai-engineer
check "tracker: add warns about that match" prints "warning: same company + role as id 1" \
  sh -c '"$1" add --list-line reasoning=off company=Acme "role=Senior AI Engineer" status=skipped url=https://acme.example.org/careers/other 2>&1' _ "$TR"
check "tracker: add still refuses that URL" exits 1 "$TR" add --list-line reasoning=off company=Acme \
  "role=Senior AI Engineer" status=skipped url=https://acme.example.org/careers/senior-ai-engineer
HOOLI_ID=$("$TR" add --list-line reasoning=off company=Hooli "role=ML Engineer" status=skipped url=https://news.ycombinator.com/item?id=9001 2>/dev/null \
  | sed -n 's/^added id \([0-9]*\):.*/\1/p')
check "tracker: dedupe --url: a monthly HN repost (new item id) is a duplicate" exits 1 "$TR" dedupe \
  --url https://news.ycombinator.com/item?id=9500 --company Hooli --role "ML Engineer"
check "tracker: dedupe --url names the earlier HN row" prints "same as tracker #$HOOLI_ID" "$TR" dedupe \
  --url https://news.ycombinator.com/item?id=9500 --company Hooli --role "ML Engineer"
# seen list: data/seen.txt
printf '%s\n' '{"url": "https://news.ycombinator.com/item?id=9700"}' '{"url": "https://www.boards.example.org/j/7/?utm_source=x"}' \
  '{"url": ""}' > "$WORK/seen_run.jsonl"
check "tracker: dedupe keeps them before seen" test "$("$TR" dedupe "$WORK/seen_run.jsonl" 2>/dev/null | wc -l)" -eq 3
check "tracker: seen appends the URLs" "$TR" seen "$WORK/seen_run.jsonl"
check "tracker: seen.txt has the two URLs" test "$(wc -l < "$S/data/seen.txt")" -eq 2
check "tracker: seen does not add a URL twice" sh -c '"$1" seen "$2" 2>/dev/null && test "$(wc -l < "$3")" -eq 2' _ \
  "$TR" "$WORK/seen_run.jsonl" "$S/data/seen.txt"
printf '%s\n' '{"url": "https://boards.example.org/j/7"}' '{"url": "https://boards.example.org/j/8"}' > "$WORK/next_run.jsonl"
check "tracker: dedupe drops a seen URL (normalised)" test "$("$TR" dedupe "$WORK/next_run.jsonl" 2>/dev/null)" = '{"url": "https://boards.example.org/j/8"}'
check "tracker: dedupe --url: a seen URL exits 1" exits 1 "$TR" dedupe --url https://boards.example.org/j/7
check "tracker: seen flags a bad line" exits 1 "$TR" seen /dev/stdin <<< "not json"
rm "$S/data/seen.txt"
check "tracker: without seen.txt everything shows again" test "$("$TR" dedupe "$WORK/next_run.jsonl" 2>/dev/null | wc -l)" -eq 2
# a row with more fields than the header is never rewritten
cp "$CSV" "$WORK/csv.bak"
printf '%s\n' '99,2020-01-01,Overflow Co,Role,,,,,,,,,,,,skipped,,,,,,,notes,EXTRA' >> "$CSV"
check "tracker: set refuses to rewrite a file with an over-long row" exits 1 "$TR" set 1 status=sent
check "tracker: the refusal names the row" prints "row id 99 (Overflow Co | Role)" \
  sh -c '"$1" set 1 status=sent 2>&1' _ "$TR"
check "tracker: add refuses too" fails "$TR" add --list-line reasoning=off company=New role=Role status=skipped
check "tracker: the over-long row's extra field is not lost" contains "$CSV" "notes,EXTRA"
cp "$WORK/csv.bak" "$CSV"
check "tracker: no data/ is an error" fails "$NOID/scripts/tracker.py" show

# required fields of a search row: refused, naming the missing field, and nothing written
cp "$CSV" "$WORK/csv.bak"
for k in reasoning requirements salary eligibility; do
  REST=()
  for pair in "${OPENED[@]}"; do [ "${pair%%=*}" = "$k" ] || REST+=("$pair"); done
  check "tracker: an opened job needs $k" prints "missing required field(s): $k=" \
    sh -c '"$@" 2>&1' _ "$TR" add company=Req role=Role status=shortlisted "${REST[@]}"
done
check "tracker: a skipped job is checked too" exits 1 "$TR" add company=Req role=Role status=skipped reasoning=off
check "tracker: a blank value does not count as filled" exits 1 "$TR" add "${OPENED[@]}" company=Req role=Role \
  status=skipped "salary= "
check "tracker: --list-line still needs reasoning" prints "missing required field(s): reasoning=" \
  sh -c '"$1" add --list-line company=Req role=Role status=skipped 2>&1' _ "$TR"
check "tracker: --list-line is refused for a shortlisted job" exits 1 "$TR" add --list-line "${OPENED[@]}" \
  company=Req role=Role status=shortlisted
# values
for bad in 2026-02-30 20260201 yesterday "not stated"; do
  check "tracker: add refuses date_posted '$bad'" prints "date_posted must be a real date" \
    sh -c '"$@" 2>&1' _ "$TR" add "${OPENED[@]}" company=Req role=Role status=shortlisted "date_posted=$bad"
done
for bad in -1 101 100.5 high nan "80/100"; do
  check "tracker: add refuses fit_score '$bad'" prints "fit_score must be a number from 0 to 100" \
    sh -c '"$@" 2>&1' _ "$TR" add "${OPENED[@]}" company=Req role=Role status=shortlisted "fit_score=$bad"
done
check "tracker: set refuses a bad date_posted" exits 1 "$TR" set 1 date_posted=2026-13-01
check "tracker: set refuses a bad fit_score" exits 1 "$TR" set 1 fit_score=200
LONG="$(printf 'x%.0s' $(seq 1 401))"
for k in requirements summary reasoning; do
  check "tracker: add refuses a too long $k" prints "$k is 401 characters, at most 400" \
    sh -c '"$@" 2>&1' _ "$TR" add "${OPENED[@]}" company=Req role=Role status=shortlisted "$k=$LONG"
  check "tracker: set refuses a too long $k" exits 1 "$TR" set 1 "$k=$LONG"
done
check "tracker: refused calls leave the file untouched" cmp -s "$CSV" "$WORK/csv.bak"
check "tracker: 400 characters, a real date and scores 0 and 100 are accepted" sh -c \
  '"$1" set 1 "summary=$2" "reasoning=$2" date_posted=2024-02-29 fit_score=0 && "$1" set 1 fit_score=100' _ "$TR" "${LONG%x}"
check "tracker: set accepts line breaks" "$TR" set 1 $'requirements=Python;\r\nSQL\n\n dbt \n'
check "tracker: line breaks become ;" prints "requirements: Python; SQL; dbt" "$TR" show 1
check "tracker: add accepts line breaks, a decimal score" "$TR" add "${OPENED[@]}" company=Lines role=Role \
  status=shortlisted $'summary=One.\nTwo.' date_posted=2026-01-31 fit_score=72.5
check "tracker: add stored the joined summary" contains "$CSV" "One.; Two."
check "tracker: show without ID leaves the long fields out" not_prints "Python" "$TR" show
check "tracker: show ID prints them" prints "eligibility: B2B ok" "$TR" show 1
check "tracker: other statuses need no search fields" "$TR" add company=Applied role=Role status=sent
check "tracker: add a skipped row with a reason" "$TR" add --list-line "reasoning=US only" company=Why role=Role \
  status=skipped date_found=2020-01-01
check "tracker: a skipped row's reasoning is its known note" prints "skipped: US only" "$TR" dedupe \
  --url https://why.example.org/2 --company Why --role Role
"$TR" add "${OPENED[@]}" "reasoning=good fit" company=Later role=Role status=shortlisted date_found=2020-01-01 >/dev/null 2>&1
LATER_ID=$("$TR" show --company Later 2>/dev/null | awk 'NR==2 {print $1}')
"$TR" set "$LATER_ID" status=skipped "notes=user: too junior" >/dev/null 2>&1
check "tracker: a skipped row's known note keeps both reasoning and notes" prints "skipped: good fit; user: too junior" \
  "$TR" dedupe --url https://later.example.org/2 --company Later --role Role

# a tracker with the old header gets the new columns on the next write, keeping every value
M="$(scaffold migrate)"
mkdir -p "$M/data"
MCSV="$M/data/applications.csv"
printf '%s\n' 'id,date_found,company,role,url,source,location_remote,company_stage,fit_score,status,folder,apply_channel,contact,date_drafted,date_sent,next_action,notes,my_column' \
  '1,2020-01-02,Old Co,Role,https://old.example.org/1,web,EU remote,seed,~70,skipped,data/x,form,jobs@old.example.org,2020-01-03,2020-01-04,wait,"US only, W-2",mine' > "$MCSV"
cp "$MCSV" "$WORK/old.csv"
check "tracker: an old tracker shows the new fields blank" prints "reasoning: " "$M/scripts/tracker.py" show 1
check "tracker: an old skipped row keeps its notes as the known note" prints "skipped: US only, W-2" \
  "$M/scripts/tracker.py" dedupe --url https://old.example.org/2 --company "Old Co" --role Role
check "tracker: reading does not rewrite it" cmp -s "$MCSV" "$WORK/old.csv"
check "tracker: an old row can be updated" "$M/scripts/tracker.py" set 1 status=closed
check "tracker: migrated header, extra column last" test "$(head -n 1 "$MCSV")" = \
  "$(head -n 1 "$M/data-template/applications.csv"),my_column"
check "tracker: migration keeps every value" python3 - "$WORK/old.csv" "$MCSV" <<'EOF'
import csv, sys
old, new = (list(csv.DictReader(open(p, newline="", encoding="utf-8"))) for p in sys.argv[1:])
old[0]["status"] = "closed"
added = set(new[0]) - set(old[0])
assert added == {"date_posted", "eligibility", "salary", "requirements", "summary", "reasoning"}, added
assert len(new) == 1 and all(new[0][k] == v for k, v in old[0].items()), new
assert all(new[0][k] == "" for k in added), new
EOF
check "tracker: no temp file left by the migration" test -z "$(find "$M/data" -name '.applications.*')"

# board_only: a job found only on a job board, added from its alert email
B="$(scaffold boardonly)"
mkdir -p "$B/data"
cp "$B/data-template/applications.csv" "$B/data/applications.csv"
BT="$B/scripts/tracker.py"
NOTE="in the Wellfound alert of 2026-03-01"
check "board_only: needs only reasoning" "$BT" add company=Solo role=Role status=board_only reasoning=fits "url=$NOTE"
check "board_only: reasoning is still required" prints "missing required field(s): reasoning=" \
  sh -c '"$1" add company=Req role=Role status=board_only 2>&1' _ "$BT"
check "board_only: --list-line is for skipped rows only" exits 1 "$BT" add --list-line reasoning=x company=Req \
  role=Role status=board_only
check "board_only: the same alert note on another job is not the same URL" "$BT" add company=Duo role=Role \
  status=board_only reasoning=fits "url=$NOTE"
check "board_only: an empty url is accepted" "$BT" add company=Trio role=Role status=board_only reasoning=fits url=
check "board_only: a second empty url is accepted" "$BT" add company=Quad role=Role status=board_only reasoning=fits url=
check "board_only: a note is not a known URL for dedupe" "$BT" dedupe --url "$NOTE"
check "board_only: show filters by it" prints "Duo" "$BT" show --status board_only
check "board_only: a real URL is still deduplicated" sh -c '"$1" add company=Url role=Role status=board_only \
  reasoning=fits url=https://jobs.example.org/u/1 && ! "$1" add company=Other role=Other status=board_only \
  reasoning=fits url=http://www.jobs.example.org/u/1/' _ "$BT"
check "board_only: set moves it to shortlisted" "$BT" set 1 status=shortlisted
check "board_only: set can close it" "$BT" set 2 status=closed

# alert_emails.py record: inbox board_only rows reach the tracker once
BA="$B/scripts/alert_emails.py"
BINB="$B/data/alerts/inbox.csv"
cp "$B/data-template/applications.csv" "$B/data/applications.csv"
echo '{"job_id": "4200000001", "title": "ML Engineer", "company": "Acme", "location": "Remote, EU"}' > "$WORK/b1.jsonl"
printf '%s\n' '{"title": "AI Engineer", "company": "Example Labs", "location": "Remote"}' \
  '{"title": "Data Scientist", "company": "Gamma Co", "location": "Remote"}' \
  '{"title": "AI Engineer", "company": "Example Labs", "location": "Remote"}' > "$WORK/b2.jsonl"
"$BA" ingest "$WORK/b1.jsonl" --source linkedin --message-id b1 --alert-date 2026-03-01 >/dev/null 2>&1
"$BA" ingest "$WORK/b2.jsonl" --source wellfound --message-id b2 --alert-date 2026-03-01 >/dev/null 2>&1
for id in linkedin:4200000001 wellfound:example-labs-ai-engineer wellfound:gamma-co-data-scientist \
  wellfound:example-labs-ai-engineer-2; do "$BA" set "$id" status=board_only >/dev/null 2>&1; done
check "record: pending --board-only lists the rows to record" prints "wellfound:gamma-co-data-scientist"$'\t'"Gamma Co" \
  "$BA" pending --board-only
check "record: needs reasoning and fit_score" exits 1 "$BA" record linkedin:4200000001 reasoning=fits
check "record: takes no other field" exits 1 "$BA" record linkedin:4200000001 reasoning=fits fit_score=70 status=sent
check "record: a refused value leaves the inbox row board_only" sh -c \
  '! "$1" record linkedin:4200000001 reasoning=fits fit_score=200 && "$1" show board_only | grep -q linkedin:4200000001' _ "$BA"
check "record: adds a LinkedIn job" "$BA" record linkedin:4200000001 "reasoning=title fits; alert line only" fit_score=70
check "record: tracker row has the status" prints "status: board_only" "$BT" show 1
check "record: tracker url is the inbox's board link" prints "url: https://www.linkedin.com/jobs/view/4200000001/" "$BT" show 1
check "record: tracker row has the alert source" prints "source: linkedin-alert" "$BT" show 1
check "record: tracker row has the alert location" prints "location_remote: Remote, EU" "$BT" show 1
check "record: the inbox row is marked promoted" prints "linkedin:4200000001" "$BA" show promoted
check "record: a second record is refused" exits 1 "$BA" record linkedin:4200000001 reasoning=fits fit_score=70
check "record: a job without a link gets the alert note" sh -c \
  '"$1" record wellfound:example-labs-ai-engineer reasoning=fits fit_score=60 && "$2" show 2 | grep -qx "url: $3"' _ \
  "$BA" "$BT" "$NOTE"
check "record: another job from the same alert is added too" "$BA" record wellfound:gamma-co-data-scientist reasoning=fits fit_score=50
check "record: a repeat of a recorded job is not added" prints "not added, same as tracker #2 (board_only, $TODAY)" \
  "$BA" record wellfound:example-labs-ai-engineer-2 reasoning=fits fit_score=60
check "record: that repeat is skipped in the inbox" grep -q '^wellfound:example-labs-ai-engineer-2,.*,skipped,' "$BINB"
check "record: nothing left to record" test -z "$("$BA" pending --board-only 2>/dev/null)"
check "record: each job is in the tracker once" test "$(tail -n +2 "$B/data/applications.csv" | wc -l)" -eq 3
# a row left board_only although its job is in the tracker (an interrupted run) is not added twice
"$BA" set linkedin:4200000001 status=board_only >/dev/null 2>&1
check "record: a known board link is not added again" prints "not added, same as tracker #1" \
  "$BA" record linkedin:4200000001 reasoning=fits fit_score=70
check "record: the tracker is unchanged" test "$(tail -n +2 "$B/data/applications.csv" | wc -l)" -eq 3
echo '{"title": "AI Engineer", "company": "Example Labs", "location": "Remote"}' > "$WORK/b3.jsonl"
"$BA" ingest "$WORK/b3.jsonl" --source wellfound --message-id b3 >/dev/null 2>&1
check "record: a later alert for a board_only job stays new, naming the row" grep -q \
  "^wellfound:example-labs-ai-engineer-3,.*,new,.*board_only #2 " "$BINB"
check "record: a repeat of a board_only job is still not recorded twice" prints "not added, same as tracker #2 (board_only" \
  sh -c '"$1" set wellfound:example-labs-ai-engineer-3 status=board_only >/dev/null && "$1" record wellfound:example-labs-ai-engineer-3 reasoning=fits fit_score=60' _ "$BA"
check "record: that repeat is skipped, the tracker unchanged" test "$(tail -n +2 "$B/data/applications.csv" | wc -l)" -eq 3

# a board_only row is filled in when the same job turns up with a readable ad (Acme: #1, board_only)
check "board_only: dedupe --url passes the employer's posting through" prints "new; same company + role as board_only #1" \
  "$BT" dedupe --url https://jobs.lever.co/acme/aaaa --company Acme --role "ML Engineer" --location "Remote, EU"
check "board_only: dedupe --url exits 0 for it" "$BT" dedupe --url https://jobs.lever.co/acme/aaaa --company Acme --role "ML Engineer"
echo '{"company": "Acme", "role": "ML Engineer", "url": "https://jobs.lever.co/acme/aaaa", "location": "Remote, EU"}' > "$WORK/acme.jsonl"
check "board_only: dedupe keeps the employer's posting" test "$("$BT" dedupe "$WORK/acme.jsonl" 2>/dev/null | wc -l)" -eq 1
check "board_only: dedupe marks it as updating row #1" prints '"known": "board_only #1:' "$BT" dedupe "$WORK/acme.jsonl"
check "board_only: dedupe counts no duplicate for it" prints "0 duplicate(s)" \
  sh -c '"$1" dedupe "$2" 2>&1 >/dev/null' _ "$BT" "$WORK/acme.jsonl"
echo '{"company": "Gamma Co", "role": "Data Scientist", "url": "https://jobs.example.org/gamma/1"}' > "$WORK/gamma.jsonl"
"$BT" set 3 status=shortlisted >/dev/null 2>&1
check "board_only: a match with a filled row is still dropped as a duplicate" test "$("$BT" dedupe "$WORK/gamma.jsonl" 2>/dev/null | wc -l)" -eq 0
check "board_only: that duplicate is still named" prints "same as tracker #3 (shortlisted" \
  sh -c '"$1" dedupe "$2" 2>&1 >/dev/null' _ "$BT" "$WORK/gamma.jsonl"
# a board_only row older than 183 days is only a "same job?" note: a fresh sighting is recorded
"$BT" add company=Oldco role="Data Lead" status=board_only reasoning=fits date_found=2020-01-01 url=in-an-old-alert >/dev/null 2>&1
echo '{"title": "Data Lead", "company": "Oldco", "location": "Remote"}' > "$WORK/oldco.jsonl"
"$BA" ingest "$WORK/oldco.jsonl" --source wellfound --message-id oldco >/dev/null 2>&1
check "board_only: an old row does not tell the helper to fill it" sh -c \
  '! grep "^wellfound:oldco-data-lead," "$1" | grep -q "fill\|board_only #"' _ "$BINB"
"$BA" set wellfound:oldco-data-lead status=board_only >/dev/null 2>&1
check "record: a fresh sighting of a board_only row older than 183 days is added" sh -c \
  '"$1" record wellfound:oldco-data-lead reasoning=fits fit_score=60 && "$1" show promoted | grep -q wellfound:oldco-data-lead' _ "$BA"
echo '{"job_id": "4200000099", "title": "ML Engineer", "company": "Acme", "location": "Remote, EU"}' > "$WORK/b4.jsonl"
"$BA" ingest "$WORK/b4.jsonl" --source linkedin --message-id b4 >/dev/null 2>&1
check "board_only: a later alert for Acme is not skipped at ingest" grep -q "^linkedin:4200000099,.*,new,.*board_only #1 " "$BINB"
check "board_only: that alert is not counted as a duplicate" prints "(0 skipped as duplicates" \
  sh -c 'echo "{\"job_id\": \"4200000098\", \"title\": \"ML Engineer\", \"company\": \"Acme\"}" > "$2/b5.jsonl" && "$1" ingest "$2/b5.jsonl" --source linkedin --message-id b5' _ "$BA" "$WORK"

# ------------------------------------------------------------------ results_page.py
R="$(scaffold results)"
mkdir -p "$R/data"
# results_csv JSON: write $R's tracker with these rows (date_found 2020-03-02 unless a row says else)
results_csv() {
  python3 - "$R/data/applications.csv" "$R/scripts" "$1" <<'EOF'
import csv, json, sys
sys.path.insert(0, sys.argv[2])
from tracker import FIELDS
with open(sys.argv[1], "w", newline="", encoding="utf-8") as f:
    w = csv.DictWriter(f, fieldnames=FIELDS, lineterminator="\n")
    w.writeheader()
    w.writerows({"date_found": "2020-03-02", **row} for row in json.loads(sys.argv[3]))
EOF
}
# cells TABLE COLUMN FILE: that column's text in every body row of <table id=TABLE>, joined by "|"
cells() {
  python3 - "$@" <<'EOF'
import sys
from html.parser import HTMLParser
table, column, path = sys.argv[1:]
class P(HTMLParser):
    inside, col, out = False, None, []
    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        if tag == "table": self.inside = a.get("id") == table
        elif tag == "td" and self.inside and a.get("data-col") == column: self.col = []
    def handle_endtag(self, tag):
        if tag == "td" and self.col is not None:
            self.out.append(" ".join(" ".join(self.col).split())); self.col = None
    def handle_data(self, data):
        if self.col is not None: self.col.append(data)
p = P(); p.feed(open(path, encoding="utf-8").read()); print("|".join(p.out))
EOF
}
RP="$R/scripts/results_page.py"
PAGE="$WORK/results.html"

results_csv '[
 {"id": "1", "company": "Low Co", "role": "Analyst", "status": "skipped", "fit_score": "40"},
 {"id": "2", "company": "Top Co", "role": "AI Engineer", "status": "shortlisted", "fit_score": "91"},
 {"id": "3", "company": "No Score Co", "role": "Intern", "status": "skipped"},
 {"id": "4", "company": "Mid Co", "role": "ML Engineer", "status": "shortlisted", "fit_score": "72.5"},
 {"id": "5", "company": "Nine Co", "role": "Tester", "status": "skipped", "fit_score": "9"}]'
"$RP" --no-open --date 2020-03-02 --out "$PAGE" >/dev/null 2>&1
check "results: read jobs, best score first, unscored last" \
  test "$(cells read company "$PAGE")" = "Top Co|Mid Co|Low Co|Nine Co|No Score Co"

results_csv '[
 {"id": "1", "company": "Read Co", "role": "AI Engineer", "status": "shortlisted", "fit_score": "80"},
 {"id": "2", "company": "Board B", "role": "Analyst", "status": "board_only", "fit_score": "30"},
 {"id": "3", "company": "Board A", "role": "Data Lead", "status": "board_only", "fit_score": "70"},
 {"id": "4", "company": "Yesterday Co", "role": "AI Engineer", "status": "shortlisted", "date_found": "2020-03-01"},
 {"id": "5", "company": "Old Board Co", "role": "AI Engineer", "status": "board_only", "date_found": "2020-03-01"},
 {"id": "6", "company": "Sent Co", "role": "AI Engineer", "status": "sent"},
 {"id": "7", "company": "Closed Co", "role": "AI Engineer", "status": "closed"}]'
"$RP" --no-open --date 2020-03-02 --out "$PAGE" >/dev/null 2>&1
check "results: main table has only that day's shortlisted and skipped rows" \
  test "$(cells read company "$PAGE")" = "Read Co"
check "results: board-only rows of that day in the second table, best first" \
  test "$(cells board company "$PAGE")" = "Board A|Board B"
results_csv "[{\"id\": \"1\", \"company\": \"Today Co\", \"role\": \"AI Engineer\", \"status\": \"shortlisted\", \"date_found\": \"$TODAY\"}]"
"$RP" --no-open --out "$PAGE" >/dev/null 2>&1
check "results: the default date is today" test "$(cells read company "$PAGE")" = "Today Co"
check "results: a date that is not YYYY-MM-DD is refused" exits 2 "$RP" --no-open --date 2/3/2020 --out "$PAGE"
check "results: without --out the page goes to data/reports/" sh -c \
  'out="$("$1" --no-open --date 2020-03-02)" && test "$out" = "$2/data/reports/results-2020-03-02.html" && test -s "$out"' _ "$RP" "$(cd "$R" && pwd -P)"

# links TABLE FILE: "text -> href" of every <a> in that table, joined by "|"
links_in() {
  python3 - "$@" <<'EOF'
import sys
from html.parser import HTMLParser
table, path = sys.argv[1:]
class P(HTMLParser):
    inside, href, text, out = False, None, "", []
    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        if tag == "table": self.inside = a.get("id") == table
        elif tag == "a" and self.inside: self.href, self.text = a.get("href"), ""
    def handle_endtag(self, tag):
        if tag == "a" and self.href is not None:
            self.out.append(f"{self.text} -> {self.href}"); self.href = None
    def handle_data(self, data):
        if self.href is not None: self.text += data
p = P(); p.feed(open(path, encoding="utf-8").read()); print("|".join(p.out))
EOF
}

results_csv '[
 {"id": "12", "company": "Acme", "role": "AI Engineer", "status": "shortlisted", "fit_score": "84",
  "url": "https://jobs.example.org/acme/1?team=ai&lang=en", "reasoning": "Fit: Python match -> apply",
  "summary": "Builds search tools.", "requirements": "Python; LLMs ; Docker"},
 {"id": "13", "company": "Beta", "role": "Analyst", "status": "skipped", "fit_score": "50"},
 {"id": "14", "company": "Example Labs", "role": "ML Engineer", "status": "board_only", "fit_score": "70",
  "url": "https://wellfound.example.org/jobs/7", "location_remote": "Remote, EU", "source": "wellfound-alert",
  "reasoning": "Fit: title; Gaps: unknown"},
 {"id": "15", "company": "Gamma", "role": "Data Lead", "status": "board_only", "fit_score": "60",
  "url": "in the Wellfound alert of 2020-03-01"}]'
"$RP" --no-open --date 2020-03-02 --out "$PAGE" >/dev/null 2>&1
check "results: recommendation follows the status" test "$(cells read recommendation "$PAGE")" = "Apply|Skip"
check "results: score" test "$(cells read score "$PAGE")" = "84|50"
check "results: reasoning" test "$(cells read reasoning "$PAGE")" = "Fit: Python match -> apply|"
check "results: summary" test "$(cells read summary "$PAGE")" = "Builds search tools.|"
check "results: requirements, one item each" test "$(cells read requirements "$PAGE")" = "Python LLMs Docker|"
check "results: tracker id of every row" test "$(cells read id "$PAGE")" = "#12|#13"
check "results: the role links to the ad; no url, no link" \
  test "$(links_in read "$PAGE")" = "AI Engineer -> https://jobs.example.org/acme/1?team=ai&lang=en"
check "results: a row without url still names its role" test "$(cells read role "$PAGE")" = "AI Engineer|Analyst"
check "results: board-only row links its role only to a real url" \
  test "$(links_in board "$PAGE")" = "ML Engineer -> https://wellfound.example.org/jobs/7"
check "results: board-only alert note is shown as text" \
  test "$(cells board where "$PAGE")" = "|in the Wellfound alert of 2020-03-01"
check "results: board-only fields" test "$(cells board location_remote "$PAGE")/$(cells board source "$PAGE")/$(cells board reasoning "$PAGE")" \
  = "Remote, EU|/wellfound-alert|/Fit: title; Gaps: unknown|"
check "results: a column empty in every board-only row is left out" not_contains "$PAGE" 'data-col="salary"'

# the page opens in the default browser: fake opener commands record what they are given
FAKE="$WORK/openers"; OPENLOG="$WORK/opened.log"; mkdir -p "$FAKE" "$WORK/nothing"
for name in open xdg-open wslview explorer.exe; do
  printf '#!/bin/sh\necho "$@" >> "%s"\n' "$OPENLOG" > "$FAKE/$name"; chmod +x "$FAKE/$name"
done
: > "$OPENLOG"
PATH="$FAKE:$PATH" "$RP" --date 2020-03-02 --out "$PAGE" >/dev/null 2>&1
check "results: the page is opened in the browser" contains "$OPENLOG" "results.html"
: > "$OPENLOG"
PATH="$FAKE:$PATH" "$RP" --no-open --date 2020-03-02 --out "$PAGE" >/dev/null 2>&1
check "results: --no-open opens nothing" test ! -s "$OPENLOG"
PYBIN="$(python3 -c 'import sys; print(sys.executable)')"
OUT="$(PATH="$WORK/nothing" "$PYBIN" "$RP" --date 2020-03-02 --out "$PAGE" 2>&1)"; RC=$?
check "results: without a browser opener the page is still written" test "$RC" -eq 0
check "results: ... and the user is told to open it" grep -q "Open the file in your browser yourself" <<< "$OUT"

results_csv '[
 {"id": "1", "company": "<script>alert(1)</script> & \"Co\"", "role": "\"><img src=x>", "status": "shortlisted",
  "url": "https://example.org/?q=\"><img src=y>", "requirements": "<b>bold</b>"},
 {"id": "2", "company": "Acme", "role": "Analyst", "status": "skipped", "url": "javascript:alert(1)"}]'
"$RP" --no-open --date 2020-03-02 --out "$PAGE" >/dev/null 2>&1
check "results: CSV text shows as written" \
  test "$(cells read company "$PAGE")" = '<script>alert(1)</script> & "Co"|Acme'
check "results: CSV text is never markup" sh -c '! grep -q "<img\|<script>alert\|<b>bold" "$1"' _ "$PAGE"
check "results: only http(s) urls become links" not_contains "$PAGE" 'href="javascript:'

# prepare_buttons TABLE FILE: "data-id label" of every per-job button in that table, joined by ","
prepare_buttons() {
  python3 - "$@" <<'EOF'
import sys
from html.parser import HTMLParser
table, path = sys.argv[1:]
class P(HTMLParser):
    inside, button, out = False, None, []
    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        if tag == "table": self.inside = a.get("id") == table
        elif tag == "button" and self.inside: self.button = [a.get("data-id"), ""]
    def handle_endtag(self, tag):
        if tag == "table": self.inside = False
        elif tag == "button" and self.button:
            self.out.append(" ".join(self.button)); self.button = None
    def handle_data(self, data):
        if self.button: self.button[1] += data
p = P(); p.feed(open(path, encoding="utf-8").read()); print(",".join(p.out))
EOF
}
results_csv '[
 {"id": "12", "company": "Acme", "role": "AI Engineer", "status": "shortlisted", "fit_score": "84"},
 {"id": "15", "company": "Beta", "role": "Analyst", "status": "skipped", "fit_score": "50"},
 {"id": "16", "company": "Gamma", "role": "Data Lead", "status": "board_only", "fit_score": "60"}]'
"$RP" --no-open --date 2020-03-02 --out "$PAGE" >/dev/null 2>&1
check "results: a Prepare documents button on every read job" \
  test "$(prepare_buttons read "$PAGE")" = "12 Prepare documents,15 Prepare documents"
check "results: no button on a board-only job" test -z "$(prepare_buttons board "$PAGE")"
check "results: a feedback box" contains "$PAGE" '<textarea id="feedback"'
check "results: a box showing the request" contains "$PAGE" '<textarea id="request" readonly'
check "results: a Copy request button" contains "$PAGE" '>Copy request</button>'
check "results: the page loads nothing from elsewhere" sh -c '! grep -q "<link\|src=\|@import\|url(" "$1"' _ "$PAGE"
check "results: a date without jobs still gives a page" sh -c \
  '"$1" --no-open --date 2019-01-01 --out "$2" && grep -q "No jobs" "$2"' _ "$RP" "$WORK/empty.html"
# the message the button copies (run with node when there is one)
if command -v node >/dev/null 2>&1; then
  python3 -c 'import re, sys; print(re.search(r"<script>(.*)</script>", open(sys.argv[1]).read(), re.S).group(1))
print("console.log(requestText(JSON.parse(process.argv[2]), process.argv[3]))")' "$PAGE" > "$WORK/request.js"
  asks() { node "$WORK/request.js" "$1" "$2"; }
  check "results: request names the chosen jobs and the feedback" \
    test "$(asks '["12","15"]' 'fewer agencies')" = "Prepare documents for #12, #15. Feedback: fewer agencies"
  check "results: request with jobs only" test "$(asks '["12"]' '  ')" = "Prepare documents for #12."
  check "results: request with feedback only" test "$(asks '[]' ' no junior roles ')" = "Feedback: no junior roles"
  check "results: nothing chosen, nothing to copy" test -z "$(asks '[]' '')"
else
  echo "skip - results: request text (no node)"
fi

# ------------------------------------------------------------------ ats_jobs.py
AJ="$S/scripts/ats_jobs.py"
ats() { "$AJ" --from-dir "$FX" "$@" 2>/dev/null; }
field() { python3 -c 'import json,sys; print("\n".join(str(json.loads(l)[sys.argv[1]]) for l in sys.stdin))' "$1"; }
check "ats: greenhouse lists every job" test "$(ats greenhouse:acme | wc -l)" -eq 4
check "ats: no title/remote filtering options" fails "$AJ" --from-dir "$FX" greenhouse:acme --remote
check "ats: greenhouse remote is empty (board reports none)" test "$(ats greenhouse:acme | field remote | sort -u)" = ""
check "ats: no department field" not_prints '"department"' ats greenhouse:acme
check "ats: old jobs are listed too (no age filter)" prints "AI Engineer, Platform" ats greenhouse:acme
check "ats: no --max-age option" fails "$AJ" --from-dir "$FX" greenhouse:acme --max-age 30
check "ats: greenhouse first_published used as date" prints '"role": "Senior AI Engineer", "location": "Remote, Europe", "remote": "", "posted": "2020-03-01"' ats greenhouse:acme
check "ats: lever board URL accepted" test "$(ats https://jobs.lever.co/example-co | wc -l)" -eq 3
check "ats: lever all locations, workplaceType as reported, epoch-ms date" prints '"location": "Exampleland; Otherland", "remote": "remote", "posted": "2020-03-01", "url": "https://jobs.lever.co/example-co/aaaa-1111"' ats lever:example-co
check "ats: no salary key when the board has none" not_prints '"salary"' ats greenhouse:acme
check "ats: lever salary from salaryRange" prints '"url": "https://jobs.lever.co/example-co/bbbb-2222", "salary": "EUR 90000-110000 per-year-salary"' ats lever:example-co
check "ats: lever salary falls back to salaryDescription" prints '"url": "https://jobs.lever.co/example-co/cccc-3333", "salary": "Competitive, 80k-95k EUR"' ats lever:example-co
check "ats: a job with an impossible date is listed" prints "Prompt Engineer" ats greenhouse:bad-date workable:test-org
check "ats: impossible date does not stop later boards" prints "LLM Engineer" ats greenhouse:bad-date workable:test-org
check "ats: impossible date is not a failure" exits 0 "$AJ" --from-dir "$FX" greenhouse:bad-date workable:test-org
check "ats: lever error payload fails" exits 1 "$AJ" --from-dir "$FX" lever:missing
check "ats: ashby skips unlisted jobs" test "$(ats ashby:example-labs | wc -l)" -eq 1
check "ats: ashby salary and secondary locations" prints '"location": "Exampleland; Otherland", "remote": "Remote", "posted": "2020-03-01", "url": "https://jobs.ashbyhq.com/example-labs/c1", "salary": "€90K – €110K"' ats https://jobs.ashbyhq.com/example-labs
check "ats: workable company name, telecommuting, hidden location dropped" \
  prints '"company": "Test Org", "role": "LLM Engineer", "location": "Springfield, Exampleland", "remote": "remote"' ats workable:test-org
check "ats: a failed board gives exit 1, others still print" prints "LLM Engineer" "$AJ" --from-dir "$FX" workable:test-org greenhouse:nope
check "ats: failed board exit code" exits 1 "$AJ" --from-dir "$FX" workable:test-org greenhouse:nope
check "ats: unknown ATS is an error" exits 1 "$AJ" --from-dir "$FX" monster:acme

# ------------------------------------------------------------------ hn_jobs.py
HN="$S/scripts/hn_jobs.py"
hn() { "$HN" --from-file "$FX/hn_thread.json" "$@" 2>/dev/null; }
check "hn: every post with text (deleted skipped)" test "$(hn | wc -l)" -eq 4
check "hn: no filtering options" fails "$HN" --from-file "$FX/hn_thread.json" --remote
check "hn: posts that say no remote are kept too" prints "no remote" hn
check "hn: no guessed company/role/remote fields" not_prints '"company"' hn
check "hn: post URL and date" prints '"url": "https://news.ycombinator.com/item?id=9001", "posted": "2020-03-02"' hn
check "hn: text starts with the post's first line" prints '"text": "Acme | Senior AI Engineer | REMOTE (Europe) | Full-time' hn
check "hn: no header field" not_prints '"header"' hn
check "hn: long posts are printed in full" prints 'END-OF-POST' hn
check "hn: links unescaped" prints '"links": ["https://acme.example.org/jobs?id=1&src=hn"]' hn
check "hn: no --chars option" fails "$HN" --from-file "$FX/hn_thread.json" --chars 10

# ------------------------------------------------------------------ webtext.html_to_text
H2T='import sys; sys.path.insert(0, sys.argv[1]); from webtext import html_to_text; print(html_to_text(sys.argv[2]))'
check "webtext: body kept when </head> is missing" prints "Airflow or similar" \
  python3 -c "$H2T" "$S/scripts" '<html><head><title>x</title><body><ul><li>Airflow or similar</li></ul></body></html>'
check "webtext: scripts and styles dropped" not_prints "tracking" \
  python3 -c "$H2T" "$S/scripts" '<p>Role</p><script>tracking()</script><style>.tracking{}</style>'

# ------------------------------------------------------------------ webtext.fetch redirects
serve_redirect() {  # serve_redirect TARGET CMD...: runs CMD with $URL pointing to a local server redirecting to TARGET
  python3 - "$@" <<'PY'
import os, subprocess, sys, threading
from http.server import BaseHTTPRequestHandler, HTTPServer
target, cmd = sys.argv[1], sys.argv[2:]
class H(BaseHTTPRequestHandler):
    def do_GET(self):
        self.send_response(302); self.send_header("Location", target); self.end_headers()
    def log_message(self, *a): pass
srv = HTTPServer(("127.0.0.1", 0), H)
threading.Thread(target=srv.serve_forever, daemon=True).start()
url = f"http://127.0.0.1:{srv.server_port}/job"
sys.exit(subprocess.run([c.replace("$URL", url) for c in cmd]).returncode)
PY
}
FETCH_REFUSES='import sys; sys.path.insert(0, sys.argv[1]); from webtext import fetch
try: fetch(sys.argv[2])
except ValueError: sys.exit(0)
except Exception: sys.exit(1)
sys.exit(1)'
check "webtext: fetch refuses a redirect to LinkedIn" serve_redirect https://www.linkedin.com/jobs/view/1/ \
  python3 -c "$FETCH_REFUSES" "$S/scripts" '$URL'
check "webtext: fetch refuses a redirect to a non-http(s) URL urllib would follow" serve_redirect ftp://example.org/x \
  python3 -c "$FETCH_REFUSES" "$S/scripts" '$URL'
check "webtext: fetch refuses LinkedIn" python3 -c "$FETCH_REFUSES" "$S/scripts" https://www.linkedin.com/jobs/view/1/
check "webtext: fetch refuses non-http URLs" python3 -c "$FETCH_REFUSES" "$S/scripts" file:///etc/hosts

echo
echo "$PASS passed, $FAIL failed"
[ "$FAIL" -eq 0 ]
