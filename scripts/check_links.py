#!/usr/bin/env python3
"""Fail if any link is a redirect/tracking wrapper instead of a plain direct URL.

Usage:
  scripts/check_links.py [paths...]   # files or folders (.tex .md .txt .html .pdf ...);
                                      # default: data/applications/ data/cv/ data/profile/
  some_command | scripts/check_links.py -   # check text on stdin (e.g. a Gmail draft body)
A PDF is never read: the links in the .tex it was built from (same path, .tex) are checked
instead, and the PDF must not be older than that .tex (rebuild it with scripts/build_pdf.sh).
Exit code 1 if a wrapped link is found, 2 if a path does not exist, a PDF has no .tex next to
it, or a PDF is older than its .tex.
"""
import pathlib
import re
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
DEFAULT_PATHS = [ROOT / "data" / "applications", ROOT / "data" / "cv", ROOT / "data" / "profile"]

BAD = re.compile(
    r"google\.[a-z.]+/url\?|[?&](ust|usg)=|[?&]source=gmail\b|safelinks\.protection\.outlook|"
    r"urldefense\.|lnkd\.in/|l\.facebook\.com/l\.php|(?<![\w.-])t\.co/|//click\.|/redirect\?|"
    r"utm_[a-z]+=",
    re.I)
TEXT = {".tex", ".md", ".txt", ".html", ".htm", ".csv", ".json"}


class Unreadable(Exception):
    pass


def pdf_source(pdf):
    """Return the .tex a PDF was built from, or raise Unreadable if it can't vouch for the PDF."""
    tex = pdf.with_suffix(".tex")
    if not tex.is_file():
        raise Unreadable(f"no {tex.name} next to the PDF, so its links can't be checked")
    if pdf.stat().st_mtime < tex.stat().st_mtime:
        raise Unreadable(f"the PDF is older than {tex.name}; rebuild it with scripts/build_pdf.sh")
    return tex


def check(name, chunks):
    bad = 0
    for c in chunks:
        for line in c.splitlines():
            if BAD.search(line):
                print(f"{name}: {line.strip()[:160]}")
                bad += 1
    return bad


def main(args):
    """Return (wrapped links found, errors)."""
    if args == ["-"]:
        return check("stdin", [sys.stdin.read()]), 0
    paths = [pathlib.Path(a) for a in args] if args else DEFAULT_PATHS
    bad = errors = 0
    seen = set()
    for root in paths:
        if not root.exists():
            print(f"ERROR: no such file or folder: {root}", file=sys.stderr)
            errors += 1
            continue
        files = [root] if root.is_file() else sorted(f for f in root.rglob("*") if f.is_file())
        for f in files:
            if f.suffix.lower() == ".pdf":
                try:
                    f = pdf_source(f)
                except Unreadable as e:
                    print(f"ERROR: {f}: {e}", file=sys.stderr)
                    errors += 1
                    continue
            if f.suffix.lower() in TEXT and f.resolve() not in seen:
                seen.add(f.resolve())
                bad += check(str(f), [f.read_text(errors="ignore")])
    return bad, errors


if __name__ == "__main__":
    n, errors = main(sys.argv[1:])
    if n:
        print(f"{n} wrapped link(s) found")
    elif errors:
        print(f"NOT CHECKED: {errors} error(s) above")
    else:
        print("OK: no redirect-wrapped links")
    sys.exit(1 if n else 2 if errors else 0)
