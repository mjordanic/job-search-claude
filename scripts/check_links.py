#!/usr/bin/env python3
"""Fail if any link is a redirect/tracking wrapper instead of a plain direct URL.

Usage:
  scripts/check_links.py [paths...]   # files or folders (.tex .md .txt .html .pdf); default: data/applications/ data/cv/ data/profile/
  some_command | scripts/check_links.py -   # check text on stdin (e.g. a Gmail draft body)
Exit code 1 if a wrapped link is found.
"""
import re, sys, pathlib

BAD = re.compile(
    r"google\.[a-z.]+/url\?|[?&](ust|usg|source=gmail)=|safelinks\.protection\.outlook|"
    r"urldefense\.|lnkd\.in/|l\.facebook\.com/l\.php|t\.co/|click\.|/redirect\?|utm_[a-z]+=",
    re.I)
TEXT = {".tex", ".md", ".txt", ".html", ".htm", ".csv", ".json"}

def pdf_uris(p):
    try:
        from pypdf import PdfReader
    except ImportError:
        return [p.read_bytes().decode("latin-1")]
    out = []
    for page in PdfReader(str(p)).pages:
        for a in page.get("/Annots") or []:
            uri = a.get_object().get("/A", {}).get("/URI")
            if uri:
                out.append(str(uri))
        out.append(page.extract_text() or "")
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
    if args == ["-"]:
        return check("stdin", [sys.stdin.read()])
    paths = [pathlib.Path(a) for a in (args or ["data/applications", "data/cv", "data/profile"])]
    bad = 0
    for root in paths:
        files = [root] if root.is_file() else [f for f in root.rglob("*") if f.is_file()]
        for f in files:
            if f.suffix == ".pdf":
                bad += check(str(f), pdf_uris(f))
            elif f.suffix in TEXT:
                bad += check(str(f), [f.read_text(errors="ignore")])
    return bad

if __name__ == "__main__":
    n = main(sys.argv[1:])
    print(f"{n} wrapped link(s) found" if n else "OK: no redirect-wrapped links")
    sys.exit(1 if n else 0)
