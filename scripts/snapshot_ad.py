#!/usr/bin/env python3
"""Save a job ad as plain text, so it survives the posting being taken down.

Usage
  scripts/snapshot_ad.py URL -o data/applications/<folder>/ad.md
  scripts/snapshot_ad.py URL --html saved_page.html -o ad.md     (a page saved earlier; tests)

Uses the page's schema.org JobPosting data when it has some (title, company, location, date,
salary, description), otherwise the page's visible text. Writes Markdown to -o (or stdout).
Exit 2, writing nothing, when the page has too little text (it probably needs JavaScript):
then save the raw page to ad.html instead (instructions/2_tailor_application.md).
Exit 3, writing nothing, for a LinkedIn URL or an ad URL that redirects to LinkedIn: do not
fetch it any other way; find the ad on the company's own site or ATS.
Exit 1 when the fetch fails. Refuses to overwrite an existing file (exit 2).
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from datetime import date
from html import unescape
from pathlib import Path
from urllib.error import URLError

sys.path.insert(0, str(Path(__file__).resolve().parent))
from webtext import LinkedInRefused, fetch, html_to_text, is_linkedin  # noqa: E402

MIN_CHARS = 400
LD_JSON = re.compile(r'<script[^>]+type="application/ld\+json"[^>]*>(.*?)</script>', re.S | re.I)


def job_posting(html: str) -> dict | None:
    for block in LD_JSON.findall(html):
        try:
            data = json.loads(block.strip())
        except ValueError:
            continue
        stack = [data]
        while stack:
            d = stack.pop()
            if isinstance(d, list):
                stack.extend(d)
            elif isinstance(d, dict):
                types = d.get("@type")
                if "JobPosting" in (types if isinstance(types, list) else [types]):
                    return d
                stack.extend(d.get("@graph", []) if isinstance(d.get("@graph"), list) else [])
    return None


def place(loc) -> str:
    out = []
    for item in loc if isinstance(loc, list) else [loc]:
        if isinstance(item, dict):
            addr = item.get("address", item)
            if isinstance(addr, dict):
                out.append(", ".join(str(addr[k]) for k in ("addressLocality", "addressRegion", "addressCountry", "name")
                                     if isinstance(addr.get(k), str) and addr.get(k)))
            elif addr:
                out.append(str(addr))
        elif item:
            out.append(str(item))
    return "; ".join(o for o in out if o)


def salary(s) -> str:
    if not isinstance(s, dict):
        return str(s or "")
    v = s.get("value") if isinstance(s.get("value"), dict) else {}
    lo, hi = v.get("minValue"), v.get("maxValue")
    amount = f"{lo}–{hi}" if lo and hi else str(lo or hi or v.get("value") or "")
    return " ".join(x for x in (s.get("currency", ""), amount, v.get("unitText", "")) if x)


def from_posting(p: dict) -> tuple[str, list[str], str]:
    org = p.get("hiringOrganization")
    company = org.get("name", "") if isinstance(org, dict) else str(org or "")
    remote = "remote (TELECOMMUTE)" if "TELECOMMUTE" in str(p.get("jobLocationType", "")) else ""
    facts = [
        ("Company", company),
        ("Location", "; ".join(x for x in (place(p.get("jobLocation")), remote) if x)),
        ("Remote eligibility", place(p.get("applicantLocationRequirements"))),
        ("Employment type", ", ".join(p["employmentType"]) if isinstance(p.get("employmentType"), list)
         else str(p.get("employmentType") or "")),
        ("Posted", str(p.get("datePosted") or "")[:10]),
        ("Valid through", str(p.get("validThrough") or "")[:10]),
        ("Salary", salary(p.get("baseSalary"))),
    ]
    title = str(p.get("title") or "")
    desc = str(p.get("description") or "")
    if "<" not in desc and "&lt;" in desc:
        desc = unescape(desc)
    return title, [f"- {k}: {v}" for k, v in facts if v], html_to_text(desc)


def snapshot(url: str, html: str) -> tuple[str, int]:
    posting = job_posting(html)
    if posting:
        title, facts, body = from_posting(posting)
    else:
        m = re.search(r"<title[^>]*>(.*?)</title>", html, re.S | re.I)
        title, facts, body = (html_to_text(m.group(1)) if m else ""), [], ""
    if len(body) < MIN_CHARS:  # no JobPosting data, or only a stub description: the page's text
        body = html_to_text(html)
    head = [f"# Job ad: {title}".rstrip(), "", f"- URL: {url}", f"- Saved: {date.today().isoformat()}"]
    return "\n".join(head + facts + ["", body, ""]), len(body)


def main(argv: list[str]) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("url")
    parser.add_argument("-o", "--output", default="", help="file to write (default: stdout)")
    parser.add_argument("--html", default="", metavar="FILE", help="read this saved page instead of fetching URL")
    a = parser.parse_args(argv)
    if is_linkedin(a.url):
        print("Refusing a LinkedIn URL (CLAUDE.md: never access linkedin.com). Find the ad on the "
              "company's own site or ATS.", file=sys.stderr)
        return 3
    if a.output and Path(a.output).exists():
        print(f"{a.output} already exists; not overwriting it.", file=sys.stderr)
        return 2
    try:
        raw = Path(a.html).read_bytes() if a.html else fetch(a.url)
    except LinkedInRefused as e:
        print(f"Not saved: {a.url} redirects to LinkedIn ({e}). Find the ad on the company's own site or ATS.",
              file=sys.stderr)
        return 3
    except (ValueError, OSError, URLError) as e:
        print(f"FAILED to fetch {a.url}: {e}", file=sys.stderr)
        return 1
    text, chars = snapshot(a.url, raw.decode("utf-8", errors="replace"))
    if chars < MIN_CHARS:
        print(f"Only {chars} characters of text: the page probably needs JavaScript. Nothing written; "
              "save the raw page to ad.html instead (instructions/2_tailor_application.md).", file=sys.stderr)
        return 2
    if a.output:
        Path(a.output).write_text(text, encoding="utf-8")
        print(f"saved {chars} characters to {a.output}", file=sys.stderr)
    else:
        sys.stdout.write(text)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
