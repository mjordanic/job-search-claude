#!/usr/bin/env bash
# Create your private data/ folder from data-template/ and make it its own git repo (branch main).
# Usage: scripts/init_data.sh [private-remote-url]
# Example: scripts/init_data.sh git@github.com:you/job-search-data.git
set -euo pipefail

ROOT="$(cd "$(dirname "$0")/.." && pwd)"
DATA="$ROOT/data"

if [ -e "$DATA" ]; then
  echo "data/ already exists; nothing to do." >&2
  echo "To add a private remote to it: git -C data remote add origin <url> && git -C data push -u origin main" >&2
  exit 1
fi

# Build in a temporary folder and move it into place only when everything worked, so a
# failure (e.g. no git user.name/user.email set) never leaves a half-made data/ behind.
TMP="$(mktemp -d "$ROOT/.init_data.XXXXXX")"
trap 'rm -rf "$TMP"' EXIT
cp -R "$ROOT/data-template/." "$TMP/"
mkdir -p "$TMP/applications" "$TMP/linkedin/incoming"
git -C "$TMP" init -q
git -C "$TMP" symbolic-ref HEAD refs/heads/main   # same as `git init -b main`, on any git version
git -C "$TMP" add -A
if ! git -C "$TMP" commit -q -m "Start private job-search data"; then
  echo "git commit failed. If git asked for your identity, set it and run this script again:" >&2
  echo "  git config --global user.name \"Your Name\"; git config --global user.email you@example.com" >&2
  exit 1
fi
if [ $# -ge 1 ]; then
  git -C "$TMP" remote add origin "$1"
fi
mv "$TMP" "$DATA"
trap - EXIT

if [ $# -ge 1 ]; then
  echo "Remote 'origin' set to $1 (make sure that repository is PRIVATE), then: cd data && git push -u origin main"
fi
cat <<EOF
Created $DATA (its own git repo on branch main; ignored by the scaffold repo).
Next:
  1. Edit data/profile/profile.md (including "Identity & contact": the templates take your name,
     email and links from there), data/profile/application_answers.md, data/profile/projects.md
  2. Replace data/cv/CV_yourname.tex with your CV (keep exactly one data/cv/CV_<name>.tex)
  3. Optional: copy templates/*.{md,tex} into data/templates/ to change their wording or layout
EOF
