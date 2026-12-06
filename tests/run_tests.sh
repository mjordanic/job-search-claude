#!/usr/bin/env bash
# Regression tests for scripts/. Synthetic data only; everything runs in a temporary copy of
# the scaffold, so your own data/ is never read or touched.
# Usage: tests/run_tests.sh        (needs bash, git, python3; pypdf and pdflatex are optional)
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
echo 'not really a pdf' > "$WORK/fake.pdf"
BLOCK="$WORK/no_pypdf"; mkdir -p "$BLOCK"; echo 'raise ImportError("blocked by test")' > "$BLOCK/pypdf.py"
check "check_links: PDF without pypdf fails closed (E4)" exits 2 env PYTHONPATH="$BLOCK" "$CL" "$WORK/fake.pdf"
if python3 -c 'import pypdf' 2>/dev/null; then
  python3 - "$WORK/wrapped.pdf" <<'EOF'
import sys
from pypdf import PdfWriter
from pypdf.annotations import Link
w = PdfWriter()
w.add_blank_page(200, 200)
w.add_annotation(0, Link(rect=(10, 10, 100, 30), url="https://www.google.com/url?q=https://a.example.org&ust=1"))
with open(sys.argv[1], "wb") as f:
    w.write(f)
EOF
  check "check_links: wrapped link annotation in a PDF flagged" exits 1 "$CL" "$WORK/wrapped.pdf"
  check "check_links: damaged PDF is an error" exits 2 "$CL" "$WORK/fake.pdf"
else
  echo "skip - pypdf not installed: PDF link tests"
fi

# ------------------------------------------------------------------ linkedin_alerts.py
LA="$S/scripts/linkedin_alerts.py"
printf 'Hello, this is not a job alert.\n' > "$WORK/empty.txt"
check "linkedin: email with no jobs is recorded, exit 0 (E9)" "$LA" ingest "$WORK/empty.txt" --message-id msg-empty
check "linkedin: that email now reports seen (E9)" "$LA" seen msg-empty
check "linkedin: no jobs and no message id is an error" fails "$LA" ingest "$WORK/empty.txt"

J="$WORK/msg-1.jsonl"
cat > "$J" <<'EOF'
{"job_id": "1234567890", "title": "ML Engineer", "company": "Acme", "location": "Germany (Remote)", "easy_apply": false, "actively_recruiting": true}
{"title": "No id here", "company": "Broken", "location": "Remote"}
not json
{"job_id": "1234567891", "title": "Data Scientist", "company": "Example Co", "location": "Springfield (On-site)"}
EOF
check "linkedin: bad JSONL lines give exit 1 (E9)" exits 1 "$LA" ingest "$J" --message-id msg-1 --query "ml engineer"
check "linkedin: valid lines saved despite bad ones (E9)" prints "Acme" "$LA" show
check "linkedin: --query stored" grep -q "ml engineer" "$S/data/linkedin/inbox.csv"
check "linkedin: message not recorded while lines are bad (E9)" fails "$LA" seen msg-1
grep -v -e Broken -e 'not json' "$J" > "$J.fixed" && mv "$J.fixed" "$J"
check "linkedin: rerun after fixing succeeds" "$LA" ingest "$J" --message-id msg-1
check "linkedin: rerun does not duplicate jobs" test "$(grep -c '^1234567890,' "$S/data/linkedin/inbox.csv")" -eq 1
check "linkedin: message recorded after the fix" "$LA" seen msg-1
check "linkedin: not-remote job filtered" prints "Example Co" "$LA" show filtered
check "linkedin: set rejects unknown status (E9)" fails "$LA" set 1234567890 status=resolvd
check "linkedin: set rejects unknown field" fails "$LA" set 1234567890 colour=red
check "linkedin: set accepts a valid status" "$LA" set 1234567890 status=resolved external_url=https://jobs.example.org/1
check "linkedin: resolved row shown" prints "jobs.example.org/1" "$LA" show resolved
check "linkedin: unpaired --message-id is an error, not ignored (E9)" fails "$LA" ingest "$J" --message-id

# ------------------------------------------------------------------ tracker.py
FX="$REPO/tests/fixtures"
TR="$S/scripts/tracker.py"
CSV="$S/data/applications.csv"
check "tracker: add a row" "$TR" add company=Acme "role=Senior AI Engineer" status=shortlisted \
  url=https://job-boards.greenhouse.io/acme/jobs/1001 fit_score=80 "notes=remote, EU; B2B ok"
check "tracker: first id is 1, date_found filled" prints "date_found: $TODAY" "$TR" show 1
check "tracker: comma in a value survives the CSV" prints "notes: remote, EU; B2B ok" "$TR" show 1
check "tracker: add refuses the same URL (www., trailing /, utm_ ignored)" exits 1 "$TR" add company=Other \
  role=Other status=shortlisted "url=https://www.job-boards.greenhouse.io/acme/jobs/1001/?utm_source=x"
check "tracker: add refuses the same company + role (case, punctuation)" exits 1 "$TR" add company=ACME \
  "role=senior ai-engineer" status=skipped
check "tracker: add refuses an unknown status" fails "$TR" add company=B role=C status=sent_maybe
check "tracker: add refuses an unknown field" fails "$TR" add company=B role=C status=skipped colour=red
check "tracker: add requires company, role, status" fails "$TR" add company=B status=skipped
check "tracker: second id is 2" "$TR" add "company=Example Co" role=Analyst status=skipped "notes=junior"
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
printf '%s\n' '{"company": "Acme", "role": "Software Engineer", "url": "https://job-boards.greenhouse.io/acme/jobs/1"}' \
  '{"company": "Acme", "role": "Software Engineer", "url": "https://job-boards.greenhouse.io/acme/jobs/2"}' > "$WORK/same_title.jsonl"
check "tracker: dedupe keeps same-title postings on one board (jobs/1 vs jobs/2)" \
  test "$("$TR" dedupe "$WORK/same_title.jsonl" 2>/dev/null | wc -l)" -eq 2
check "tracker: dedupe --url: same company + role, other posting on the same board is new" "$TR" dedupe \
  --url https://job-boards.greenhouse.io/acme/jobs/1002 --company Acme --role "Senior AI Engineer"
check "tracker: dedupe --url: same company + role on another host is known" exits 1 "$TR" dedupe \
  --url https://acme.example.org/careers/senior-ai-engineer --company Acme --role "Senior AI Engineer"
check "tracker: add refuses the same company + role on another host" exits 1 "$TR" add company=Acme \
  "role=Senior AI Engineer" status=shortlisted url=https://acme.example.org/careers/senior-ai-engineer
check "tracker: add accepts the same company + role as another posting on the same board" "$TR" add company=Acme \
  "role=Senior AI Engineer" status=skipped url=https://job-boards.greenhouse.io/acme/jobs/1002
check "tracker: add still refuses that posting's URL" exits 1 "$TR" add company=Acme \
  "role=Senior AI Engineer" status=skipped url=https://job-boards.greenhouse.io/acme/jobs/1002
"$TR" add company=Hooli "role=ML Engineer" status=skipped url=https://news.ycombinator.com/item?id=9001 >/dev/null 2>&1
check "tracker: dedupe treats a monthly HN repost (new item id) as the same job" test -z "$(printf '%s\n' \
  '{"company": "Hooli", "role": "ML Engineer", "url": "https://news.ycombinator.com/item?id=9500"}' | "$TR" dedupe 2>/dev/null)"
check "tracker: add refuses a monthly HN repost (new item id)" exits 1 "$TR" add company=Hooli "role=ML Engineer" \
  status=shortlisted url=https://news.ycombinator.com/item?id=9500
check "tracker: no data/ is an error" fails "$NOID/scripts/tracker.py" show

# ------------------------------------------------------------------ ats_jobs.py
AJ="$S/scripts/ats_jobs.py"
ats() { "$AJ" --from-dir "$FX" "$@" 2>/dev/null; }
field() { python3 -c 'import json,sys; print("\n".join(str(json.loads(l)[sys.argv[1]]) for l in sys.stdin))' "$1"; }
check "ats: greenhouse lists every job" test "$(ats greenhouse:acme | wc -l)" -eq 4
check "ats: --title keeps matching titles (alternatives)" test "$(ats greenhouse:acme --title "ai engineer" --title "ml engineer" | wc -l)" -eq 3
check "ats: --remote uses the location text" test "$(ats greenhouse:acme --remote | field role | tr '\n' '|')" = "Senior AI Engineer|Office Manager|AI Engineer, Platform|"
AGE="$(python3 -c 'from datetime import date; print((date.today() - date(2010, 1, 1)).days)')"
check "ats: --max-age drops old jobs" not_prints "AI Engineer, Platform" ats greenhouse:acme --max-age "$AGE"
check "ats: --max-age keeps jobs without a date" prints "ML Engineer" ats greenhouse:acme --max-age "$AGE"
check "ats: greenhouse first_published used as date" prints "2020-03-01" ats greenhouse:acme --title senior
check "ats: lever board URL accepted" test "$(ats https://jobs.lever.co/example-co | wc -l)" -eq 2
check "ats: lever workplaceType remote" test "$(ats lever:example-co --remote | field url)" = "https://jobs.lever.co/example-co/aaaa-1111"
check "ats: lever all locations, epoch-ms date" prints '"location": "Exampleland; Otherland", "remote": true, "posted": "2020-03-01"' ats lever:example-co
check "ats: lever error payload fails" exits 1 "$AJ" --from-dir "$FX" lever:missing
check "ats: ashby skips unlisted jobs" test "$(ats ashby:example-labs | wc -l)" -eq 1
check "ats: ashby salary and secondary locations" prints '"location": "Exampleland; Otherland", "remote": true, "posted": "2020-03-01", "salary": "€90K – €110K"' ats https://jobs.ashbyhq.com/example-labs
check "ats: workable company name, telecommuting, hidden location dropped" \
  prints '"company": "Test Org", "role": "LLM Engineer", "url": "https://apply.workable.com/j/ABC123", "location": "Springfield, Exampleland", "remote": true' ats workable:test-org
check "ats: a failed board gives exit 1, others still print" prints "LLM Engineer" "$AJ" --from-dir "$FX" workable:test-org greenhouse:nope
check "ats: failed board exit code" exits 1 "$AJ" --from-dir "$FX" workable:test-org greenhouse:nope
check "ats: unknown ATS is an error" exits 1 "$AJ" --from-dir "$FX" monster:acme

# ------------------------------------------------------------------ hn_jobs.py
HN="$S/scripts/hn_jobs.py"
hn() { "$HN" --from-file "$FX/hn_thread.json" "$@" 2>/dev/null; }
check "hn: every post with text (deleted skipped)" test "$(hn | wc -l)" -eq 3
check "hn: --remote drops 'no remote'" test "$(hn --remote | field company | tr '\n' '|')" = "Acme|Test Org|"
check "hn: --include matches whole words" test "$(hn --remote --include Europe --include EMEA | field company)" = "Acme"
check "hn: --title" test "$(hn --title pytorch | field company)" = "Test Org"
check "hn: header, role, post URL" prints '"company": "Acme", "role": "Senior AI Engineer", "header": "Acme | Senior AI Engineer | REMOTE (Europe) | Full-time", "url": "https://news.ycombinator.com/item?id=9001"' hn
check "hn: links unescaped" prints '"links": ["https://acme.example.org/jobs?id=1&src=hn"]' hn --include Europe
check "hn: --chars cuts the excerpt" prints '"text": "Acme | Sen…"' hn --include Europe --chars 10

# ------------------------------------------------------------------ snapshot_ad.py
SA="$S/scripts/snapshot_ad.py"
AD="$WORK/ad.md"
check "snapshot: JobPosting data saved" "$SA" https://acme.example.org/jobs/1 --html "$FX/ad_jsonld.html" -o "$AD"
check "snapshot: title" contains "$AD" "# Job ad: Senior AI Engineer"
check "snapshot: URL and company" contains "$AD" "- Company: Acme"
check "snapshot: remote eligibility" contains "$AD" "- Remote eligibility: Exampleland; Otherland"
check "snapshot: salary" contains "$AD" "- Salary: EUR 90000–110000 YEAR"
check "snapshot: list items kept" contains "$AD" "- Experience shipping LLM features to production"
check "snapshot: HTML entities decoded" contains "$AD" "flexible hours & a yearly"
check "snapshot: refuses to overwrite" exits 2 "$SA" https://acme.example.org/jobs/1 --html "$FX/ad_jsonld.html" -o "$AD"
check "snapshot: page text without JobPosting" prints "SQL & dbt" "$SA" https://example.org/ml --html "$FX/ad_plain.html"
check "snapshot: scripts, styles, nav, footer dropped" not_prints "tracking" "$SA" https://example.org/ml --html "$FX/ad_plain.html"
check "snapshot: footer dropped" not_prints "Cookie settings" "$SA" https://example.org/ml --html "$FX/ad_plain.html"
check "snapshot: JavaScript page exits 2" exits 2 "$SA" https://example.org/js --html "$FX/ad_js.html" -o "$WORK/js.md"
check "snapshot: JavaScript page writes nothing" test ! -e "$WORK/js.md"
check "snapshot: refuses LinkedIn (exit 3)" exits 3 "$SA" https://www.linkedin.com/jobs/view/1234567890/
check "snapshot: refuses non-http URLs" exits 1 "$SA" file:///etc/hosts
check "snapshot: body kept when </head> is missing" prints "- Airflow or similar" "$SA" https://example.org/de --html "$FX/ad_unclosed_head.html"
"$SA" https://acme.example.org/jobs/2 --html "$FX/ad_jsonld_escaped.html" -o "$WORK/escaped.md" 2>/dev/null
check "snapshot: entity-escaped JobPosting description becomes text" contains "$WORK/escaped.md" "- 5+ years of Python"
check "snapshot: no literal tags from an escaped description" not_contains "$WORK/escaped.md" "<li>"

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
check "snapshot: ad redirecting to LinkedIn exits 3, writes nothing" exits 3 serve_redirect https://www.linkedin.com/jobs/view/1/ \
  "$SA" '$URL' -o "$WORK/li.md"
check "snapshot: nothing written for a LinkedIn redirect" test ! -e "$WORK/li.md"

echo
echo "$PASS passed, $FAIL failed"
[ "$FAIL" -eq 0 ]
