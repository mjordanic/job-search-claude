#!/usr/bin/env bash
# Compile a .tex file to PDF next to it (two passes), remove aux files,
# and print page count + a check that the text layer is extractable.
# Usage: scripts/build_pdf.sh path/to/file.tex
set -euo pipefail

if [ $# -lt 1 ]; then
  echo "Usage: $0 path/to/file.tex" >&2
  exit 1
fi

TEX="$1"
DIR="$(cd "$(dirname "$TEX")" && pwd)"
BASE="$(basename "$TEX" .tex)"

cd "$DIR"
for _ in 1 2; do
  if ! pdflatex -interaction=nonstopmode -halt-on-error "$BASE.tex" > "$BASE.build.log" 2>&1; then
    echo "LaTeX error in $TEX, last lines of the log:" >&2
    grep -n -A3 '^!' "$BASE.build.log" | head -20 >&2 || tail -20 "$BASE.build.log" >&2
    exit 1
  fi
done
rm -f "$BASE.aux" "$BASE.log" "$BASE.out" "$BASE.build.log"

PDF="$DIR/$BASE.pdf"
PAGES="?"
if command -v pdfinfo >/dev/null 2>&1; then
  PAGES="$(pdfinfo "$PDF" | awk '/^Pages:/ {print $2}')"
else
  echo "WARNING: pdfinfo not found (install poppler: see README); page count NOT checked" >&2
fi
echo "Built: $PDF (pages: $PAGES)"

if command -v pdftotext >/dev/null 2>&1; then
  TEXT="$(pdftotext "$PDF" - 2>/dev/null || true)"
  if [ "$(printf %s "$TEXT" | wc -w)" -gt 50 ]; then
    echo "Text layer: OK"
  else
    echo "WARNING: little or no extractable text; check the text layer" >&2
  fi
else
  echo "WARNING: pdftotext not found (install poppler: see README); text layer NOT checked" >&2
fi
