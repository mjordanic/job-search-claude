#!/usr/bin/env python3
"""Fail if an application still contains template placeholders.

Usage:
  scripts/check_placeholders.py data/applications/<folder> [more files or folders...]

Checks the files that leave your computer: email.md, answers.md and every .tex file
(notes.md is your own working file and is skipped). Flags unfilled {{PLACEHOLDERS}},
the generic identity ("Your Name", you@example.com, example.com, your-profile, "City, Country"),
"PARAGRAPH n" stubs, TODO markers, and in email.md any <!-- comment --> left in the text.
LaTeX comment lines (starting with %) are ignored.
Exit code 1 if anything is found, 2 if a path does not exist.
"""
import re
import sys
from pathlib import Path

PATTERNS = re.compile(
    r"\{\{[A-Z_]+\}\}|Your Name|YOUR NAME|you@example\.com|(?<![\w.-])example\.com|your-profile|"
    r"City, Country|PARAGRAPH [0-9]|\bTODO\b|<question verbatim>")
CHECKED = {"email.md", "answers.md"}


def files_in(path: Path) -> list[Path]:
    if path.is_file():
        return [path]
    return sorted(f for f in path.rglob("*")
                  if f.is_file() and (f.name in CHECKED or f.suffix == ".tex"))


def check(path: Path) -> int:
    found = 0
    for n, line in enumerate(path.read_text(encoding="utf-8", errors="replace").splitlines(), 1):
        if path.suffix == ".tex" and line.lstrip().startswith("%"):
            continue
        hits = PATTERNS.findall(line)
        if path.name == "email.md" and ("<!--" in line or "-->" in line):
            hits.append("template comment")
        if hits:
            print(f"{path}:{n}: {', '.join(dict.fromkeys(hits))}: {line.strip()[:120]}")
            found += 1
    return found


def main(args: list[str]) -> int:
    if not args:
        print(__doc__, file=sys.stderr)
        return 2
    missing = [a for a in args if not Path(a).exists()]
    for a in missing:
        print(f"ERROR: no such file or folder: {a}", file=sys.stderr)
    if missing:
        return 2
    found = sum(check(f) for a in args for f in files_in(Path(a)))
    print(f"{found} line(s) with placeholders" if found else "OK: no placeholders left")
    return 1 if found else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
