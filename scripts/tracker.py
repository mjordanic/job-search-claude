#!/usr/bin/env python3
"""The tracker, data/applications.csv, without reading the whole file into the conversation.

Commands
  dedupe [FILE]       read job candidates as JSONL (one {"company", "role", "url", ...} per line)
                      from FILE or stdin and print only those not in the tracker yet. A job is
                      known when its URL (ignoring http/https, www., a trailing /, #fragment and
                      utm_ parameters) is already in a row, or its company + role (ignoring case and
                      punctuation) is, unless both URLs are on the same host: different
                      postings on one job board (e.g. one per location) are different jobs.
                      Hacker News posts (news.ycombinator.com) always match on company + role,
                      since each month's thread reposts the same job under a new item.
                      The count of dropped jobs goes to stderr.
  dedupe --url URL [--company C --role R]
                      check one job: exit 1 and print the matching row if it is known, else exit 0.
  add key=value ...   append one row. company, role and status are required; id (next number)
                      and date_found (today) are filled in. Refuses a job that is already known.
  set ID key=value ...
                      update fields of the row with that id, e.g. status=cv_ready folder=...
  show [ID]           one row, all fields. Without ID: a compact table of every row
                      (--status S and --company TEXT narrow it down).

Columns and statuses are the ones in CLAUDE.md. Unknown fields and statuses are refused.
Writes go through a temporary file, so an error never leaves a half-written tracker.
"""
from __future__ import annotations

import argparse
import csv
import json
import os
import re
import sys
import tempfile
from datetime import date
from pathlib import Path
from urllib.parse import parse_qsl, urlencode, urlsplit

ROOT = Path(__file__).resolve().parent.parent
TRACKER = ROOT / "data" / "applications.csv"

FIELDS = [
    "id", "date_found", "company", "role", "url", "source", "location_remote", "company_stage",
    "fit_score", "status", "folder", "apply_channel", "contact", "date_drafted", "date_sent",
    "next_action", "notes",
]
STATUSES = ("shortlisted", "cv_ready", "drafted", "sent", "interview", "rejected", "offer",
            "skipped", "closed")
TABLE = {"id": 4, "status": 11, "fit_score": 5, "company": 22, "role": 32, "next_action": 30}


# ---------------------------------------------------------------- keys
def url_key(url: str) -> str:
    url = (url or "").strip()
    if not url:
        return ""
    parts = urlsplit(url if "://" in url else "https://" + url)
    host = parts.netloc.lower().removeprefix("www.")
    query = urlencode([(k, v) for k, v in parse_qsl(parts.query) if not k.lower().startswith("utm_")])
    return host + parts.path.rstrip("/") + ("?" + query if query else "")


def name_key(company: str, role: str) -> str:
    def norm(s: str) -> str:
        return " ".join(re.sub(r"[^\w]+", " ", (s or "").lower()).split())
    c, r = norm(company), norm(role)
    return f"{c}|{r}" if c and r else ""


def host(key: str) -> str:
    return re.split(r"[/?]", key, maxsplit=1)[0]


def separate_postings(u: str, ru: str) -> bool:
    return bool(u and ru) and host(u) == host(ru) != "news.ycombinator.com"


def find(rows: list[dict], url: str = "", company: str = "", role: str = "") -> dict | None:
    u, n = url_key(url), name_key(company, role)
    for r in rows:
        ru = url_key(r.get("url", ""))
        if u and ru == u:
            return r
        if n and name_key(r.get("company", ""), r.get("role", "")) == n and not separate_postings(u, ru):
            return r
    return None


# ---------------------------------------------------------------- storage
def read() -> tuple[list[str], list[dict]]:
    if not TRACKER.exists():
        sys.exit(f"No tracker at {TRACKER}. Run scripts/init_data.sh first (see README).")
    with TRACKER.open(newline="", encoding="utf-8") as f:
        reader = csv.DictReader(f)
        rows = list(reader)
        header = list(reader.fieldnames or FIELDS)
    missing = [k for k in FIELDS if k not in header]
    return header + missing, rows  # keep any extra columns the user added


def write(header: list[str], rows: list[dict]) -> None:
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
        out[k] = v
    return out


def next_id(rows: list[dict]) -> str:
    nums = [int(r["id"]) for r in rows if (r.get("id") or "").strip().isdigit()]
    return str(max(nums, default=0) + 1)


# ---------------------------------------------------------------- commands
def cmd_dedupe(a: argparse.Namespace) -> int:
    _, rows = read()
    if a.url or a.company or a.role:
        if bool(a.company) != bool(a.role):
            sys.exit("--company and --role go together")
        hit = find(rows, a.url, a.company, a.role)
        if hit:
            print(f"known: id {hit.get('id')} [{hit.get('status')}] {hit.get('company')} | {hit.get('role')} | {hit.get('url')}")
            return 1
        print("new")
        return 0
    src = open(a.file, encoding="utf-8") if a.file and a.file != "-" else sys.stdin
    seen: list[dict] = list(rows)
    kept = dropped = bad = 0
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
        if find(seen, job.get("url", ""), job.get("company", ""), job.get("role", "")):
            dropped += 1
            continue
        seen.append({"url": job.get("url", ""), "company": job.get("company", ""), "role": job.get("role", "")})
        sys.stdout.write(json.dumps(job, ensure_ascii=False) + "\n")
        kept += 1
    print(f"{kept} new, {dropped} already in the tracker or repeated" + (f", {bad} bad line(s)" if bad else ""),
          file=sys.stderr)
    return 1 if bad else 0


def cmd_add(a: argparse.Namespace) -> int:
    header, rows = read()
    row = parse_pairs(a.pairs, header)
    for k in ("company", "role", "status"):
        if not row.get(k, "").strip():
            sys.exit(f"{k}= is required")
    hit = find(rows, row.get("url", ""), row["company"], row["role"])
    if hit:
        print(f"already in the tracker: id {hit.get('id')} [{hit.get('status')}] {hit.get('company')} | {hit.get('role')}",
              file=sys.stderr)
        return 1
    row.setdefault("id", next_id(rows))
    if any(r.get("id") == row["id"] for r in rows):
        sys.exit(f"id {row['id']} is already used")
    row.setdefault("date_found", date.today().isoformat())
    rows.append(row)
    write(header, rows)
    print(f"added id {row['id']}: {row['company']} | {row['role']} [{row['status']}]")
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
    p.set_defaults(func=cmd_dedupe)
    p = sub.add_parser("add", help="append one row: company=... role=... status=... [key=value ...]")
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
