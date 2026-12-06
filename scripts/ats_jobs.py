#!/usr/bin/env python3
"""Every open job on companies' public ATS job boards, as compact JSONL (one job per line).

Usage
  scripts/ats_jobs.py BOARD [BOARD ...] [--max-age DAYS]

BOARD is ATS:slug, or the board's URL:
  greenhouse:acme   https://job-boards.greenhouse.io/acme  (or boards.greenhouse.io/acme)
  lever:acme        https://jobs.lever.co/acme       lever-eu:acme   https://jobs.eu.lever.co/acme
  ashby:acme        https://jobs.ashbyhq.com/acme
  workable:acme     https://apply.workable.com/acme

Options
  --max-age DAYS  drop jobs published more than DAYS ago (jobs without a valid date are kept)
  --from-dir DIR  read saved feeds DIR/<ats>_<slug>.json instead of the network (tests)

This is a fetcher, not a filter: it does not judge titles, remoteness or region. Claude reads
the list and decides what fits the profile.
Each output line: {"company", "role", "location", "remote", "posted", "url", "salary", "source"}.
"location" and "remote" are exactly what the board reports ("remote" is the board's
workplace field, e.g. "remote", "hybrid", "onsite"; "" when the board has none, as on
Greenhouse). "salary" is only present when the board publishes one.
Uses only the vendors' public job-board feeds; no login, no scraping. A board that fails
(wrong slug, network) is reported on stderr and the exit code is 1; the others still print.
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from datetime import date, datetime, timezone
from pathlib import Path
from urllib.error import HTTPError, URLError

sys.path.insert(0, str(Path(__file__).resolve().parent))
from webtext import fetch_json  # noqa: E402

FEEDS = {
    "greenhouse": "https://boards-api.greenhouse.io/v1/boards/{slug}/jobs",
    "lever": "https://api.lever.co/v0/postings/{slug}?mode=json",
    "lever-eu": "https://api.eu.lever.co/v0/postings/{slug}?mode=json",
    "ashby": "https://api.ashbyhq.com/posting-api/job-board/{slug}?includeCompensation=true",
    "workable": "https://apply.workable.com/api/v1/widget/accounts/{slug}",
}
BOARD_URLS = [
    (r"(?:job-)?boards\.greenhouse\.io/(?:embed/job_board\?for=)?([\w-]+)", "greenhouse"),
    (r"jobs\.eu\.lever\.co/([\w.-]+)", "lever-eu"),
    (r"jobs\.lever\.co/([\w.-]+)", "lever"),
    (r"jobs\.ashbyhq\.com/([\w.%-]+)", "ashby"),
    (r"apply\.workable\.com/([\w-]+)", "workable"),
]


def parse_board(arg: str) -> tuple[str, str]:
    for pattern, ats in BOARD_URLS:
        m = re.search(pattern, arg, re.I)
        if m:
            return ats, m.group(1)
    ats, sep, slug = arg.partition(":")
    if not sep or ats.lower() not in FEEDS or not slug:
        raise ValueError(f"unknown board {arg!r}: use ATS:slug with ATS one of {', '.join(FEEDS)}, or the board URL")
    return ats.lower(), slug


def day(value) -> str:
    """ISO date (YYYY-MM-DD) from an ISO timestamp, a date, or epoch milliseconds."""
    if value in (None, ""):
        return ""
    if isinstance(value, (int, float)):
        return datetime.fromtimestamp(value / 1000, tz=timezone.utc).date().isoformat()
    m = re.match(r"\d{4}-\d{2}-\d{2}", str(value))
    return m.group(0) if m else ""


def job(company, role, url, location, remote, posted, salary="", source=""):
    out = {
        "company": company, "role": (role or "").strip(), "location": location or "",
        "remote": str(remote or "").strip(), "posted": day(posted), "url": url or "",
    }
    if salary:
        out["salary"] = salary
    out["source"] = source
    return out


def greenhouse(data, slug):
    for j in data.get("jobs", []):
        yield job(j.get("company_name") or slug, j.get("title"), j.get("absolute_url"),
                  (j.get("location") or {}).get("name"), "",
                  j.get("first_published") or j.get("updated_at"), source="ats:greenhouse")


def lever_salary(j) -> str:
    r = j.get("salaryRange") or {}
    span = "-".join(str(r[k]) for k in ("min", "max") if r.get(k) not in (None, ""))
    if span:
        return " ".join(x for x in (r.get("currency"), span, r.get("interval")) if x)
    return (j.get("salaryDescriptionPlain") or j.get("salaryDescription") or "").strip()


def lever(data, slug, source="ats:lever"):
    if not isinstance(data, list):  # e.g. {"ok": false, "error": "Document not found"}
        raise ValueError((data or {}).get("error") or "unexpected Lever response")
    for j in data:
        cat = j.get("categories") or {}
        locs = cat.get("allLocations") or ([cat["location"]] if cat.get("location") else [])
        yield job(slug, j.get("text"), j.get("hostedUrl"), "; ".join(locs),
                  j.get("workplaceType", ""), j.get("createdAt"), salary=lever_salary(j), source=source)


def ashby(data, slug):
    for j in data.get("jobs", []):
        if j.get("isListed") is False:
            continue
        locs = [j.get("location") or ""] + [s.get("location", "") for s in j.get("secondaryLocations") or []]
        comp = j.get("compensation") or {}
        yield job(slug, j.get("title"), j.get("jobUrl"), "; ".join(l for l in locs if l),
                  j.get("workplaceType") or ("Remote" if j.get("isRemote") else ""),
                  j.get("publishedAt"), salary=comp.get("compensationTierSummary", ""), source="ats:ashby")


def workable(data, slug):
    company = data.get("name") or slug
    for j in data.get("jobs", []):
        locs = [", ".join(x for x in (l.get("city"), l.get("country")) if x)
                for l in j.get("locations") or [] if not l.get("hidden")]
        if not locs:
            locs = [", ".join(x for x in (j.get("city"), j.get("country")) if x)]
        yield job(company, j.get("title"), j.get("url") or j.get("shortlink"), "; ".join(l for l in locs if l),
                  "remote" if j.get("telecommuting") else "", j.get("published_on") or j.get("created_at"),
                  source="ats:workable")


PARSERS = {"greenhouse": greenhouse, "lever": lever, "ashby": ashby, "workable": workable,
           "lever-eu": lambda d, s: lever(d, s, "ats:lever-eu")}


def load(ats: str, slug: str, from_dir: str):
    if from_dir:
        return json.loads((Path(from_dir) / f"{ats}_{slug}.json").read_text(encoding="utf-8"))
    return fetch_json(FEEDS[ats].format(slug=slug))


def keep(j: dict, a: argparse.Namespace, today: date) -> bool:
    if a.max_age is None or not j["posted"]:
        return True
    try:
        return (today - date.fromisoformat(j["posted"])).days <= a.max_age
    except ValueError:
        return True


def main(argv: list[str]) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("boards", nargs="+", metavar="BOARD")
    parser.add_argument("--max-age", type=int, default=None, metavar="DAYS")
    parser.add_argument("--from-dir", default="", metavar="DIR", help="read saved feeds instead of the network")
    a = parser.parse_args(argv)
    today, failed = date.today(), 0
    for arg in a.boards:
        try:
            ats, slug = parse_board(arg)
            jobs = list(PARSERS[ats](load(ats, slug, a.from_dir), slug))
        except (ValueError, OSError, HTTPError, URLError, AttributeError, KeyError, TypeError) as e:
            print(f"{arg}: FAILED ({e})", file=sys.stderr)
            failed += 1
            continue
        kept = [j for j in jobs if keep(j, a, today)]
        for j in kept:
            sys.stdout.write(json.dumps(j, ensure_ascii=False) + "\n")
        print(f"{ats}:{slug}: {len(jobs)} open, {len(kept)} kept", file=sys.stderr)
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
