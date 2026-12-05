#!/usr/bin/env bash
# Create a new application folder from the templates.
# Usage: scripts/new_application.sh "CompanyName" "Short-Role" ["Exact role title from the ad"]
# Example: scripts/new_application.sh "Procter & Gamble" "Senior-AI-Engineer" "Senior AI Engineer (LLMs)"
#
# Reads the master CV from data/cv/CV_<name>.tex (exactly one such file) and the templates
# from data/templates/ when a file exists there, otherwise from templates/.
# Fills {{COMPANY}}, {{ROLE}}, {{DATE}}, {{CV_PREFIX}}, {{COMPANY_FILE}} and the identity fields
# {{NAME}}, {{EMAIL}}, {{WEBSITE}}, {{WEBSITE_LABEL}}, {{LINKEDIN}}, {{LOCATION}} from
# data/profile/profile.md ("Identity & contact"). Values are inserted literally (no regex), and
# LaTeX-escaped in .tex files. Identity fields still marked TODO in the profile stay as
# {{PLACEHOLDERS}}; scripts/check_placeholders.py reports them.
# Creates data/applications/YYYY-MM-DD_CompanyName_Short-Role/ (all files, or nothing on error).
set -euo pipefail

if [ $# -lt 2 ]; then
  echo "Usage: $0 \"CompanyName\" \"Short-Role\" [\"Exact role title from the ad\"]" >&2
  exit 1
fi

ROOT="$(cd "$(dirname "$0")/.." && pwd)"
DATA="$ROOT/data"
[ -d "$DATA" ] || { echo "No data/ folder. Run scripts/init_data.sh first (see README)." >&2; exit 1; }

# master CV: data/cv/CV_<name>.tex
shopt -s nullglob
CVS=("$DATA"/cv/CV_*.tex)
shopt -u nullglob
if [ "${#CVS[@]}" -ne 1 ]; then
  echo "Expected exactly one master CV at data/cv/CV_<name>.tex, found ${#CVS[@]}." >&2
  exit 1
fi
MASTER_CV="${CVS[0]}"
CV_PREFIX="$(basename "$MASTER_CV" .tex)"   # e.g. CV_smith

# Python does the string work: "clean" makes a file-name-safe slug, "fill" fills a template,
# "profile" prints the identity fields from profile.md as KEY=value lines.
PY='
import os, re, sys, unicodedata

def clean(s):
    s = unicodedata.normalize("NFKD", s).encode("ascii", "ignore").decode()
    s = re.sub(r"\s+", "-", s.strip())
    s = re.sub(r"[^A-Za-z0-9_-]", "", s)
    return re.sub(r"-{2,}", "-", s).strip("-")

TEX_SPECIAL = {"\\": r"\textbackslash{}", "&": r"\&", "%": r"\%", "$": r"\$", "#": r"\#",
               "_": r"\_", "{": r"\{", "}": r"\}", "~": r"\textasciitilde{}", "^": r"\textasciicircum{}"}
URL_KEYS = {"EMAIL", "WEBSITE", "LINKEDIN"}

def tex(value, key):
    if key in URL_KEYS:  # used inside \href{...} / \nolinkurl{...}: only these need escaping there
        return value.replace("%", r"\%").replace("#", r"\#")
    return "".join(TEX_SPECIAL.get(c, c) for c in value)

def fill(path, mode):
    text = open(path, encoding="utf-8").read()
    # templates written for older versions of this script
    text = text.replace("{{CV_PREFIX}}_{{COMPANY}}", "{{CV_PREFIX}}_{{COMPANY_FILE}}")
    text = text.replace("cover_letter_{{COMPANY}}", "cover_letter_{{COMPANY_FILE}}")
    def sub(m):
        value = os.environ.get("FILL_" + m.group(1), "")
        if not value:
            return m.group(0)  # unknown or unset: left for check_placeholders.py
        return tex(value, m.group(1)) if mode == "tex" else value
    sys.stdout.write(re.sub(r"\{\{([A-Z_]+)\}\}", sub, text))

def profile(path):
    fields = {"Name": "NAME", "Email": "EMAIL", "Website": "WEBSITE", "LinkedIn": "LINKEDIN",
              "Location": "LOCATION"}
    if not os.path.exists(path):
        return
    for line in open(path, encoding="utf-8"):
        m = re.match(r"\s*[-*]\s*(Name|Email|Website|LinkedIn|Location)\b[^:]*:\s*(.*)", line)
        if not m or fields[m.group(1)] is None:
            continue
        key, value = fields[m.group(1)], m.group(2).replace("**", "").strip()
        fields[m.group(1)] = None  # first match only
        if key in ("NAME", "LOCATION"):
            value = value.split(" (")[0].strip()  # drop "(ASCII fallback …)" / "(time zone)"
        elif value:
            value = value.split()[0].strip("<>")
        if not value or "TODO" in value:
            continue
        print(f"{key}={value}")
        if key == "WEBSITE":
            print("WEBSITE_LABEL=" + re.sub(r"^https?://(www\.)?", "", value).rstrip("/"))

cmd = sys.argv[1]
if cmd == "clean":
    print(clean(sys.argv[2]))
elif cmd == "fill":
    fill(sys.argv[2], sys.argv[3])
elif cmd == "profile":
    profile(sys.argv[2])
'
py() { python3 -c "$PY" "$@"; }

COMPANY_RAW="$1"
ROLE_SLUG_RAW="$2"
ROLE_TITLE="${3:-${ROLE_SLUG_RAW//-/ }}"   # exact title for the documents; default: slug with spaces
COMPANY="$(py clean "$COMPANY_RAW")"
ROLE="$(py clean "$ROLE_SLUG_RAW")"
if [ -z "$COMPANY" ] || [ -z "$ROLE" ]; then
  echo "Company and role must contain at least one letter or digit (got \"$COMPANY_RAW\", \"$ROLE_SLUG_RAW\")." >&2
  exit 1
fi
DATE="$(date +%F)"
DIR="$DATA/applications/${DATE}_${COMPANY}_${ROLE}"

if [ -e "$DIR" ]; then
  echo "Already exists: $DIR" >&2
  exit 1
fi

# values for the templates (passed as environment variables, so no quoting or regex issues)
export FILL_COMPANY="$COMPANY_RAW" FILL_COMPANY_FILE="$COMPANY" FILL_ROLE="$ROLE_TITLE" \
       FILL_DATE="$DATE" FILL_CV_PREFIX="$CV_PREFIX"
PROFILE_VALUES="$(py profile "$DATA/profile/profile.md")"
while IFS='=' read -r key value; do
  [ -n "$key" ] && export "FILL_$key=$value"
done <<< "$PROFILE_VALUES"
for key in NAME EMAIL WEBSITE LINKEDIN LOCATION; do
  var="FILL_$key"
  [ -n "${!var:-}" ] || echo "Note: ${key} is not set in data/profile/profile.md; {{${key}}} stays in the templates." >&2
done

# personal template if present, else the generic one
tpl() { if [ -f "$DATA/templates/$1" ]; then echo "$DATA/templates/$1"; else echo "$ROOT/templates/$1"; fi; }

# build in a temporary folder and move it into place at the end: an error leaves nothing behind
mkdir -p "$DATA/applications"
TMP="$(mktemp -d "$DATA/applications/.new_application.XXXXXX")"
trap 'rm -rf "$TMP"' EXIT

py fill "$(tpl notes.md)" text          > "$TMP/notes.md"
py fill "$(tpl email.md)" text          > "$TMP/email.md"
py fill "$(tpl answers.md)" text        > "$TMP/answers.md"
py fill "$(tpl cover_letter.tex)" tex   > "$TMP/cover_letter_${COMPANY}.tex"

# tailored CV = copy of the master with a "Tailored for" comment after the first line
{ head -n 1 "$MASTER_CV"; echo "% Tailored for: ${ROLE_TITLE}, ${COMPANY_RAW}"; tail -n +2 "$MASTER_CV"; } \
  > "$TMP/${CV_PREFIX}_${COMPANY}.tex"

mv "$TMP" "$DIR"
trap - EXIT
echo "$DIR"
