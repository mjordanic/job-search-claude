#!/usr/bin/env bash
# Create a new application folder from the templates.
# Usage: scripts/new_application.sh "CompanyName" "Short-Role"
# Example: scripts/new_application.sh "Acme" "Senior-AI-Engineer"
#
# Reads the master CV from data/cv/CV_<name>.tex (exactly one such file) and the templates
# from data/templates/ when a file exists there, otherwise from templates/.
# Creates data/applications/YYYY-MM-DD_CompanyName_Short-Role/.
set -euo pipefail

if [ $# -lt 2 ]; then
  echo "Usage: $0 \"CompanyName\" \"Short-Role\"" >&2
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

# keep only letters, digits, - and _ (spaces become -)
clean() { echo "$1" | sed 's/[[:space:]]\+/-/g; s/[^A-Za-z0-9_-]//g'; }

COMPANY_RAW="$1"
ROLE_RAW="$2"
COMPANY="$(clean "$COMPANY_RAW")"
ROLE="$(clean "$ROLE_RAW")"
DATE="$(date +%F)"
DIR="$DATA/applications/${DATE}_${COMPANY}_${ROLE}"

if [ -e "$DIR" ]; then
  echo "Already exists: $DIR" >&2
  exit 1
fi
mkdir -p "$DIR"

# personal template if present, else the generic one
tpl() { if [ -f "$DATA/templates/$1" ]; then echo "$DATA/templates/$1"; else echo "$ROOT/templates/$1"; fi; }

# placeholders: {{COMPANY}} = display name in text, clean name in file names
fill() {
  sed -e "s|{{CV_PREFIX}}_{{COMPANY}}|${CV_PREFIX}_${COMPANY}|g" \
      -e "s|cover_letter_{{COMPANY}}|cover_letter_${COMPANY}|g" \
      -e "s|{{CV_PREFIX}}|${CV_PREFIX}|g" \
      -e "s|{{COMPANY}}|${COMPANY_RAW}|g" \
      -e "s|{{ROLE}}|${ROLE_RAW//-/ }|g" \
      -e "s|{{DATE}}|${DATE}|g" "$1"
}

fill "$(tpl notes.md)"         > "$DIR/notes.md"
fill "$(tpl email.md)" | sed "s|${CV_PREFIX}_${COMPANY_RAW}|${CV_PREFIX}_${COMPANY}|g" > "$DIR/email.md"
fill "$(tpl answers.md)"       > "$DIR/answers.md"
fill "$(tpl cover_letter.tex)" > "$DIR/cover_letter_${COMPANY}.tex"

# tailored CV = copy of the master with a "Tailored for" comment after the first line
{ head -n 1 "$MASTER_CV"; echo "% Tailored for: ${ROLE_RAW//-/ }, ${COMPANY_RAW}"; tail -n +2 "$MASTER_CV"; } \
  > "$DIR/${CV_PREFIX}_${COMPANY}.tex"

echo "$DIR"
