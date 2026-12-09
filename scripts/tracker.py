#!/usr/bin/env python3
"""The tracker, data/applications.csv, without reading the whole file into the conversation.

Commands
  dedupe [FILE]       read job candidates as JSONL (one {"company", "role", "url", ...} per line)
                      from FILE or stdin and drop those whose URL (ignoring http/https, www.,
                      a trailing /, #fragment and utm_ parameters) is already in a tracker row, in
                      data/seen.txt, or earlier in the same input. A job whose company + role
                      (ignoring case and punctuation) matches a row found in the last 183 days
                      is a duplicate: dropped, and named on stderr with that row ("same as
                      tracker #12 (shortlisted, 2026-03-01)"). Exceptions: a `board_only` row
                      is never a duplicate: the job is kept with "known": "board_only #N: ..."
                      and fills row #N with `set` instead of being added. If that row is
                      `skipped` and the job's "location" differs from the row's
                      location_remote, it is kept with a "known" note. A match with an older
                      row is kept with a "known" note naming it (e.g. "id 12 skipped: US
                      only"), for Claude to judge. The counts go to stderr.
  dedupe --url URL [--company C --role R [--location L]]
                      check one job: exit 1 if its URL is in the tracker or data/seen.txt, or
                      it is a duplicate as above; else exit 0 (and name any older row, or
                      skipped row elsewhere, with the same company + role).
  seen FILE           append the URLs in FILE (JSONL of the candidates Claude judged, e.g.
                      data/shortlists/YYYY-MM-DD_judged.jsonl) to data/seen.txt, so later dedupe
                      runs drop them. Delete data/seen.txt to see every job again.
  add [--list-line] key=value ...
                      append one row. company, role and status are required; id (next number)
                      and date_found (today) are filled in. A search row (status shortlisted,
                      skipped or board_only) has further required fields, see below. Refuses a URL that is
                      already in a row; a row with the same company + role is printed as a
                      warning.
  set ID key=value ...
                      update fields of the row with that id, e.g. status=cv_ready folder=...
  show [ID]           one row, all fields. Without ID: a compact table of every row
                      (--status S and --company TEXT narrow it down).

Columns and statuses are the ones in CLAUDE.md. Unknown fields and statuses are refused.
  requirements   must-haves plus key nice-to-haves, short phrases separated by ";"
  summary        2-3 sentences on what the job is, never the full ad text
  reasoning      why the job fits and is worth applying to, its gaps and work mode, or why it
                 was skipped; written before fit_score, which follows from it
  salary         as the ad states it, or "not stated"
  eligibility    contract type and legal limits (B2B ok, employees only / W-2, work
                 authorisation, visa sponsorship, clearance), or "not stated"

Required on `add` of a shortlisted or skipped row: reasoning, and for a job whose posting was
opened also requirements, salary and eligibility ("not stated" counts as filled). A job recorded
without its posting ever being opened is added with --list-line (status=skipped only) and needs
only reasoning. A board_only row (a job found only on a job board, scored from its alert email) needs
only reasoning too. Rows already in the tracker, and rows with another status, may leave them blank.

The url of a board_only row without a board link is a note ("in the Wellfound alert of
2026-03-01"). A value with spaces and no "://" is such a note, never compared as a URL.

Checked on `add` and `set`, for the values given: line breaks become "; "; date_posted is a
real date (YYYY-MM-DD) or empty; fit_score is a number from 0 to 100 or empty; requirements,
summary and reasoning have at most 400 characters (refused, never cut).

A tracker whose header lacks a column gets it on the next write: the columns are then put in
the order of CLAUDE.md, extra ones last, and every value is kept. Writes go through a temporary
file, so an error never leaves a half-written tracker, and are refused while a row has more
fields than the header (fix that row by hand first).
"""
from __future__ import annotations

import argparse
import csv
import json
import os
import re
import sys
import tempfile
from datetime import date, timedelta
from pathlib import Path
from urllib.parse import parse_qsl, urlencode, urlsplit

ROOT = Path(__file__).resolve().parent.parent
TRACKER = ROOT / "data" / "applications.csv"
SEEN = ROOT / "data" / "seen.txt"

FIELDS = [
    "id", "date_found", "company", "role", "url", "source", "date_posted", "location_remote",
    "eligibility", "salary", "company_stage", "requirements", "summary", "fit_score", "reasoning",
    "status", "folder", "apply_channel", "contact", "date_drafted", "date_sent", "next_action",
    "notes",
]
STATUSES = ("board_only", "shortlisted", "cv_ready", "drafted", "sent", "interview", "rejected",
            "offer", "skipped", "closed")
DUPLICATE_DAYS = 183  # a company + role match with a row found this recently is a duplicate
SEARCH_STATUSES = ("shortlisted", "skipped", "board_only")  # the statuses a search adds
OPENED_FIELDS = ("requirements", "salary", "eligibility")  # not asked of an unopened job
MAX_CHARS = {"requirements": 400, "summary": 400, "reasoning": 400}
TABLE = {"id": 4, "status": 11, "fit_score": 5, "company": 22, "role": 32, "next_action": 30}


# ---------------------------------------------------------------- keys
def url_key(url: str) -> str:
    url = (url or "").strip()
    if not url or ("://" not in url and any(c.isspace() for c in url)):  # empty, or a note
        return ""
    parts = urlsplit(url if "://" in url else "https://" + url)
    host = parts.netloc.lower().removeprefix("www.")
    query = urlencode([(k, v) for k, v in parse_qsl(parts.query) if not k.lower().startswith("utm_")])
    return host + parts.path.rstrip("/") + ("?" + query if query else "")


def norm(s: str) -> str:
    return " ".join(re.sub(r"[^\w]+", " ", (s or "").lower()).split())


def name_key(company: str, role: str) -> str:
    c, r = norm(company), norm(role)
    return f"{c}|{r}" if c and r else ""


def found_on(r: dict) -> date | None:
    try:
        return date.fromisoformat((r.get("date_found") or "").strip())
    except ValueError:
        return None


class Index:
    """Tracker rows looked up by normalised URL and by company + role."""

    def __init__(self, rows: list[dict]):
        self.urls: dict[str, dict] = {}
        self.names: dict[str, list[dict]] = {}
        for r in rows:
            self.add(r)

    def add(self, r: dict) -> None:
        u, n = url_key(r.get("url", "")), name_key(r.get("company", ""), r.get("role", ""))
        if u:
            self.urls.setdefault(u, r)
        if n:
            self.names.setdefault(n, []).append(r)

    def by_url(self, url: str) -> dict | None:
        u = url_key(url)
        return self.urls.get(u) if u else None

    def by_name(self, company: str, role: str) -> dict | None:
        n = name_key(company, role)
        return self.names.get(n, [None])[0] if n else None

    def duplicate(self, company: str, role: str, location: str = "") -> tuple[dict | None, dict | None]:
        """(row this job duplicates, row to name in a "same job?" note); at most one is set.

        Duplicate: same company + role as a row found in the last DUPLICATE_DAYS days, unless
        that row is `skipped` and this job's location differs from its location_remote.
        A `board_only` row (known from the job board only) is never a duplicate: the job is the
        row's posting, to be filled into it, so the row is returned as the "same job" row."""
        rows = self.names.get(name_key(company, role), []) if name_key(company, role) else []
        if not rows:
            return None, None
        since = date.today() - timedelta(days=DUPLICATE_DAYS)
        recent = [r for r in rows if (found_on(r) or date.min) >= since]
        if not recent:
            return None, rows[-1]
        filled = [r for r in recent if r.get("status") != "board_only"]
        if not filled:  # only board_only rows: the job is to be filled into one, not dropped
            return None, max(recent, key=found_on)
        r = max(filled, key=found_on)
        if r.get("status") == "skipped" and norm(location) and norm(location) != norm(r.get("location_remote", "")):
            return None, r
        return r, None


def fillable(r: dict | None) -> bool:
    """A `board_only` row found within DUPLICATE_DAYS: the same job's ad is to be filled into it."""
    return bool(r) and r.get("status") == "board_only" and (found_on(r) or date.min) >= date.today() - timedelta(days=DUPLICATE_DAYS)


def same_as(r: dict) -> str:
    return f"same as tracker #{r.get('id')} ({r.get('status')}, {r.get('date_found')})"


def describe(r: dict) -> str:
    if fillable(r):
        return (f"board_only #{r.get('id')}: this is that row's posting; fill row #{r.get('id')} with "
                "tracker.py set, add no new row")
    keys = ("reasoning", "notes") if r.get("status") == "skipped" else ("notes",)
    why = "; ".join(v for v in ((r.get(k) or "").strip() for k in keys) if v)
    return f"id {r.get('id')} {r.get('status')}" + (f": {why}" if why else "")


def read_seen() -> set[str]:
    if not SEEN.exists():
        return set()
    return {k for k in (url_key(l) for l in SEEN.read_text(encoding="utf-8").splitlines()) if k}


# ---------------------------------------------------------------- storage
def read() -> tuple[list[str], list[dict]]:
    if not TRACKER.exists():
        sys.exit(f"No tracker at {TRACKER}. Run scripts/init_data.sh first (see README).")
    with TRACKER.open(newline="", encoding="utf-8") as f:
        reader = csv.DictReader(f)
        rows = list(reader)
        header = list(reader.fieldnames or FIELDS)
    if any(k not in header for k in FIELDS):  # an older tracker: the next write migrates it
        header = FIELDS + [k for k in header if k not in FIELDS]  # keep the user's extra columns
    return header, rows


def write(header: list[str], rows: list[dict]) -> None:
    for r in rows:
        if r.get(None):  # csv.DictReader puts fields beyond the header under the key None
            sys.exit(f"row id {r.get('id') or '?'} ({r.get('company')} | {r.get('role')}) has more fields "
                     f"than the header; fix it in {TRACKER} by hand. Nothing was written.")
    fd, tmp = tempfile.mkstemp(dir=TRACKER.parent, prefix=".applications.", suffix=".csv")
    try:
        with os.fdopen(fd, "w", newline="", encoding="utf-8") as f:
            w = csv.DictWriter(f, fieldnames=header, extrasaction="ignore", lineterminator="\n")
            w.writeheader()
            for r in rows:
                w.writerow({k: r.get(k) or "" for k in header})
        os.replace(tmp, TRACKER)
    except BaseException:
        os.unlink(tmp)
        raise


def clean_value(key: str, value: str) -> str:
    """The value as it is stored; exits when the column does not accept it."""
    lines = value.splitlines()
    if lines != [value]:
        value = "; ".join(p for p in (line.strip().strip(";").strip() for line in lines) if p)
    if key == "date_posted" and value.strip():
        value = value.strip()
        try:
            if not re.fullmatch(r"\d{4}-\d{2}-\d{2}", value):
                raise ValueError
            date.fromisoformat(value)
        except ValueError:
            sys.exit(f"date_posted must be a real date as YYYY-MM-DD (leave it out if unknown), got {value!r}")
    if key == "fit_score" and value.strip():
        value = value.strip()
        if not re.fullmatch(r"\d+(\.\d+)?", value) or float(value) > 100:
            sys.exit(f"fit_score must be a number from 0 to 100, got {value!r}")
    if len(value) > MAX_CHARS.get(key, len(value)):
        sys.exit(f"{key} is {len(value)} characters, at most {MAX_CHARS[key]} are allowed: "
                 "shorten it. Nothing was written.")
    return value


def parse_pairs(pairs: list[str], header: list[str]) -> dict:
    out = {}
    for p in pairs:
        k, eq, v = p.partition("=")
        if not eq:
            sys.exit(f"expected key=value, got {p!r}")
        if k not in header:
            sys.exit(f"unknown field {k!r}; valid: {', '.join(header)}")
        if k == "status" and v not in STATUSES:
            sys.exit(f"unknown status {v!r}; valid: {', '.join(STATUSES)}")
        out[k] = clean_value(k, v)
    return out


def next_id(rows: list[dict]) -> str:
    nums = [int(r["id"]) for r in rows if (r.get("id") or "").strip().isdigit()]
    return str(max(nums, default=0) + 1)


# ---------------------------------------------------------------- commands
def read_jsonl(src) -> tuple[list[dict], int]:
    """The JSON objects in src, and the number of bad lines (each reported on stderr)."""
    jobs, bad = [], 0
    for n, line in enumerate(src, 1):
        if not line.strip():
            continue
        try:
            job = json.loads(line)
            if not isinstance(job, dict):
                raise ValueError("not a JSON object")
        except ValueError as e:
            print(f"line {n}: skipped, not a JSON object ({e})", file=sys.stderr)
            bad += 1
            continue
        jobs.append(job)
    return jobs, bad


def cmd_dedupe(a: argparse.Namespace) -> int:
    _, rows = read()
    index, seen = Index(rows), read_seen()
    if a.url or a.company or a.role:
        if bool(a.company) != bool(a.role):
            sys.exit("--company and --role go together")
        hit = index.by_url(a.url)
        if hit:
            print(f"known: id {hit.get('id')} [{hit.get('status')}] {hit.get('company')} | {hit.get('role')} | {hit.get('url')}")
            return 1
        if url_key(a.url) in seen:
            print(f"seen in an earlier search ({SEEN.name}), not in the tracker")
            return 1
        dup, similar = index.duplicate(a.company, a.role, a.location)
        if dup:
            print(f"duplicate: {same_as(dup)} | {dup.get('url')}")
            return 1
        print("new" + (f"; same company + role as {describe(similar)} | {similar.get('url')}" if similar else ""))
        return 0
    src = open(a.file, encoding="utf-8") if a.file and a.file != "-" else sys.stdin
    batch: set[str] = set()
    jobs, bad = read_jsonl(src)
    kept = known = in_seen = repeated = duplicates = 0
    for job in jobs:
        u = url_key(job.get("url", ""))
        if u and u in index.urls:
            known += 1
            continue
        if u in seen:
            in_seen += 1
            continue
        if u in batch:
            repeated += 1
            continue
        if u:
            batch.add(u)
        dup, similar = index.duplicate(str(job.get("company") or ""), str(job.get("role") or ""),
                                       str(job.get("location") or ""))
        if dup:
            print(f"duplicate: {job.get('company')} | {job.get('role')} | {job.get('url')}: {same_as(dup)}",
                  file=sys.stderr)
            duplicates += 1
            continue
        if similar:
            job["known"] = describe(similar)
        sys.stdout.write(json.dumps(job, ensure_ascii=False) + "\n")
        kept += 1
    print(f"{kept} new, {known} already in the tracker, {in_seen} seen before, {repeated} repeated, "
          f"{duplicates} duplicate(s) of a recent tracker row"
          + (f", {bad} bad line(s)" if bad else ""), file=sys.stderr)
    return 1 if bad else 0


def cmd_seen(a: argparse.Namespace) -> int:
    if not TRACKER.parent.is_dir():
        sys.exit(f"No data/ folder at {TRACKER.parent}. Run scripts/init_data.sh first (see README).")
    have = read_seen()
    new: list[str] = []
    with open(a.file, encoding="utf-8") as src:
        jobs, bad = read_jsonl(src)
    for job in jobs:
        url = str(job.get("url") or "").strip()
        k = url_key(url)
        if k and k not in have:
            have.add(k)
            new.append(url)
    if new:
        with SEEN.open("a", encoding="utf-8") as f:
            f.write("".join(u + "\n" for u in new))
    print(f"{len(new)} URL(s) added to {SEEN}", file=sys.stderr)
    return 1 if bad else 0


def cmd_add(a: argparse.Namespace) -> int:
    header, rows = read()
    row = parse_pairs(a.pairs, header)
    for k in ("company", "role", "status"):
        if not row.get(k, "").strip():
            sys.exit(f"{k}= is required")
    if a.list_line and row["status"] != "skipped":
        sys.exit("--list-line is for a job dropped without opening it: status=skipped only")
    if row["status"] in SEARCH_STATUSES:
        unopened = a.list_line or row["status"] == "board_only"
        needed = ("reasoning",) if unopened else ("reasoning",) + OPENED_FIELDS
        missing = [k for k in needed if not row.get(k, "").strip()]
        if missing:
            sys.exit(f"missing required field(s): {', '.join(k + '=' for k in missing)} "
                     '(write "not stated" where the ad says nothing; --list-line, for a job '
                     "dropped without opening it, needs only reasoning=). Nothing was written.")
    index = Index(rows)
    hit = index.by_url(row.get("url", ""))
    if hit:
        print(f"already in the tracker: id {hit.get('id')} [{hit.get('status')}] {hit.get('company')} | {hit.get('role')}",
              file=sys.stderr)
        return 1
    similar = index.by_name(row["company"], row["role"])
    if not row.get("id", "").strip():
        row["id"] = next_id(rows)
    if any(r.get("id") == row["id"] for r in rows):
        sys.exit(f"id {row['id']} is already used")
    row.setdefault("date_found", date.today().isoformat())
    rows.append(row)
    write(header, rows)
    print(f"added id {row['id']}: {row['company']} | {row['role']} [{row['status']}]")
    if similar:
        print(f"warning: same company + role as {describe(similar)} | {similar.get('url')}", file=sys.stderr)
    return 0


def cmd_set(a: argparse.Namespace) -> int:
    header, rows = read()
    updates = parse_pairs(a.pairs, header)
    if "id" in updates:
        sys.exit("the id cannot be changed")
    matches = [r for r in rows if r.get("id") == a.id]
    if len(matches) != 1:
        sys.exit(f"id {a.id}: {'not in the tracker' if not matches else 'used by several rows; fix the CSV by hand'}")
    matches[0].update(updates)
    write(header, rows)
    print(f"updated id {a.id}: " + ", ".join(f"{k}={v}" for k, v in updates.items()))
    return 0


def cmd_show(a: argparse.Namespace) -> int:
    header, rows = read()
    if a.id:
        matches = [r for r in rows if r.get("id") == a.id]
        if not matches:
            sys.exit(f"id {a.id} not in the tracker")
        for r in matches:
            for k in header:
                print(f"{k}: {r.get(k) or ''}")
        return 0
    if a.status:
        rows = [r for r in rows if r.get("status") == a.status]
    if a.company:
        rows = [r for r in rows if a.company.lower() in (r.get("company") or "").lower()]
    print("  ".join(k.ljust(w) for k, w in TABLE.items()))
    for r in rows:
        print("  ".join((r.get(k) or "")[:w].ljust(w) for k, w in TABLE.items()).rstrip())
    print(f"{len(rows)} row(s)", file=sys.stderr)
    return 0


def main(argv: list[str]) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = parser.add_subparsers(dest="command", required=True)
    p = sub.add_parser("dedupe", help="keep only JSONL jobs not in the tracker, or check one job")
    p.add_argument("file", nargs="?", help="JSONL file (default: stdin)")
    p.add_argument("--url", default="")
    p.add_argument("--company", default="")
    p.add_argument("--role", default="")
    p.add_argument("--location", default="", help="the job's location, for the skipped-row exception")
    p.set_defaults(func=cmd_dedupe)
    p = sub.add_parser("seen", help="append the URLs of judged candidates (JSONL) to data/seen.txt")
    p.add_argument("file", help="judged candidates JSONL, e.g. data/shortlists/YYYY-MM-DD_judged.jsonl")
    p.set_defaults(func=cmd_seen)
    p = sub.add_parser("add", help="append one row: company=... role=... status=... [key=value ...]")
    p.add_argument("--list-line", action="store_true",
                   help="a job dropped on its list line, never opened: needs only reasoning=")
    p.add_argument("pairs", nargs="+", metavar="key=value")
    p.set_defaults(func=cmd_add)
    p = sub.add_parser("set", help="update one row: ID key=value ...")
    p.add_argument("id")
    p.add_argument("pairs", nargs="+", metavar="key=value")
    p.set_defaults(func=cmd_set)
    p = sub.add_parser("show", help="one row in full, or a compact table")
    p.add_argument("id", nargs="?")
    p.add_argument("--status", choices=STATUSES)
    p.add_argument("--company", default="", help="substring, case ignored")
    p.set_defaults(func=cmd_show)
    a = parser.parse_args(argv)
    return a.func(a)


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
