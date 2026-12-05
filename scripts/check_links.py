#!/usr/bin/env python3
"""Fail if any link is a redirect/tracking wrapper instead of a plain direct URL.

Usage:
  scripts/check_links.py [paths...]   # files or folders (.tex .md .txt .html .pdf ...);
                                      # default: data/applications/ data/cv/ data/profile/
  some_command | scripts/check_links.py -   # check text on stdin (e.g. a Gmail draft body)
Exit code 1 if a wrapped link is found, 2 if a path does not exist or a PDF can't be read
(PDFs need pypdf: pip install pypdf).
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


def pdf_uris(p):
    try:
        from pypdf import PdfReader
    except ImportError:
        raise Unreadable("pypdf is not installed (pip install pypdf); links inside PDFs can't be checked")
    out = []
    try:
        for page in PdfReader(str(p)).pages:
            for a in page.get("/Annots") or []:
                uri = a.get_object().get("/A", {}).get("/URI")
                if uri:
                    out.append(str(uri))
            out.append(page.extract_text() or "")
    except Exception as e:  # damaged or encrypted PDF
        raise Unreadable(f"can't read PDF: {e}")
    return out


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
    for root in paths:
        if not root.exists():
            print(f"ERROR: no such file or folder: {root}", file=sys.stderr)
            errors += 1
            continue
        files = [root] if root.is_file() else sorted(f for f in root.rglob("*") if f.is_file())
        for f in files:
            if f.suffix.lower() == ".pdf":
                try:
                    bad += check(str(f), pdf_uris(f))
                except Unreadable as e:
                    print(f"ERROR: {f}: {e}", file=sys.stderr)
                    errors += 1
            elif f.suffix.lower() in TEXT:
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
