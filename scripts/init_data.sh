#!/usr/bin/env bash
# Create your private data/ folder from data-template/ and make it its own git repo.
# Usage: scripts/init_data.sh [private-remote-url]
# Example: scripts/init_data.sh git@github.com:you/job-search-data.git
set -euo pipefail

ROOT="$(cd "$(dirname "$0")/.." && pwd)"
DATA="$ROOT/data"

if [ -e "$DATA" ]; then
  echo "data/ already exists; nothing to do." >&2
  exit 1
fi

cp -R "$ROOT/data-template" "$DATA"
mkdir -p "$DATA/applications" "$DATA/linkedin/incoming"
cd "$DATA"
git init -q
git add -A
git commit -q -m "Start private job-search data"
if [ $# -ge 1 ]; then
  git remote add origin "$1"
  echo "Remote 'origin' set to $1 (make sure that repository is PRIVATE), then: cd data && git push -u origin main"
fi

cat <<EOF
Created $DATA (its own git repo; ignored by the scaffold repo).
Next:
  1. Edit data/profile/profile.md, data/profile/application_answers.md, data/profile/projects.md
  2. Replace data/cv/CV_yourname.tex with your CV (keep exactly one data/cv/CV_<name>.tex)
  3. Optional: copy templates/*.{md,tex} into data/templates/ and put your name/links in them
EOF
