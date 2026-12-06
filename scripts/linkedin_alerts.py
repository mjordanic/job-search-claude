#!/usr/bin/env python3
"""LinkedIn job-alert inbox: turns LinkedIn alert EMAILS into a list of jobs to look up
elsewhere. It never contacts LinkedIn: it only reads text you already received by email.

Inbox file: data/linkedin/inbox.csv (one row per LinkedIn job id, deduplicated).

Commands
  ingest FILE.jsonl --message-id ID [--alert-date YYYY-MM-DD] [--query "alert keywords"]
        FILE has one job per line (Claude writes it after reading the alert email):
            {"job_id": "1234567890", "title": "...", "company": "...", "location": "...",
             "easy_apply": false, "actively_recruiting": true}
        New jobs are appended with status `new` (or `skipped` if company + role are already in
        applications.csv). The script does not judge location or work mode: Claude sets
        `filtered` itself, with a reason in `notes`, using data/profile/profile.md.
        Already-seen job ids are skipped. The message id is remembered so an email is never
        processed twice (see `seen`).
        A file with no jobs is still recorded as processed (with a warning), so the email is
        not retried forever. A line that is not valid JSON or has no numeric job_id is
        reported and skipped; the valid lines are saved, the message is NOT recorded, and the
        exit code is 1: fix the file and run ingest again (already-saved jobs are not duplicated).
  seen MESSAGE_ID     exit 0 + print "seen" if that email was already ingested, else exit 1.
  pending             list rows with status `new` (jobs still to be found elsewhere).
  set JOB_ID key=value [key=value ...]
                      update fields, e.g. external_url=... apply_channel=ashby status=resolved
  show [STATUS]       print the inbox (optionally only one status) as a table.

Statuses: new → resolved (found off LinkedIn) / ambiguous (several matching postings) /
linkedin_only (only on LinkedIn: the candidate opens it) / filtered (Claude: does not fit
the profile) / promoted (added to applications.csv) / skipped.
"""
from __future__ import annotations

import argparse
import csv
import json
import sys
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "data"
INBOX = DATA / "linkedin" / "inbox.csv"
SEEN = DATA / "linkedin" / "processed_messages.txt"
APPLICATIONS = DATA / "applications.csv"

FIELDS = [
    "linkedin_job_id", "alert_date", "alert_message_id", "alert_query", "title", "company",
    "location", "easy_apply", "actively_recruiting", "linkedin_url",
    "external_url", "apply_channel", "status", "notes",
]
STATUSES = ("new", "resolved", "ambiguous", "linkedin_only", "filtered", "promoted", "skipped")


# ---------------------------------------------------------------- links
def canonical_url(job_id: str) -> str:
    """Tracking-free public link, for the candidate to click. Claude does NOT fetch it."""
    return f"https://www.linkedin.com/jobs/view/{job_id}/"


# ---------------------------------------------------------------- storage
def read_inbox() -> list[dict]:
    if not INBOX.exists():
        return []
    with INBOX.open(newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))


def write_inbox(rows: list[dict]) -> None:
    INBOX.parent.mkdir(parents=True, exist_ok=True)
    with INBOX.open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=FIELDS)
        w.writeheader()
        for r in rows:
            w.writerow({k: r.get(k, "") for k in FIELDS})


def applied_pairs() -> set[tuple[str, str]]:
    if not APPLICATIONS.exists():
        return set()
    with APPLICATIONS.open(newline="", encoding="utf-8") as f:
        return {(r.get("company", "").strip().lower(), r.get("role", "").strip().lower())
                for r in csv.DictReader(f)}


def seen_messages() -> set[str]:
    return set(SEEN.read_text().split()) if SEEN.exists() else set()


# ---------------------------------------------------------------- commands
def record_seen(msg_id: str) -> None:
    if msg_id:
        SEEN.parent.mkdir(parents=True, exist_ok=True)
        with SEEN.open("a") as f:
            f.write(msg_id + "\n")


def read_jsonl(raw: str) -> tuple[list[dict], list[str]]:
    """Valid jobs, plus one error message per bad line."""
    jobs, errors = [], []
    for n, line in enumerate(raw.splitlines(), 1):
        if not line.strip():
            continue
        try:
            job = json.loads(line)
        except json.JSONDecodeError as e:
            errors.append(f"line {n}: not valid JSON ({e.msg})")
            continue
        if not isinstance(job, dict) or not str(job.get("job_id", "")).strip().isdigit():
            errors.append(f"line {n}: missing or non-numeric job_id")
            continue
        for k in ("title", "company", "location"):
            job[k] = str(job.get(k) or "")
        jobs.append(job)
    return jobs, errors


def cmd_ingest(a: argparse.Namespace) -> int:
    path, msg_id, query = Path(a.file), a.message_id, a.query
    alert_date = a.alert_date or date.today().isoformat()

    if msg_id and msg_id in seen_messages():
        print(f"message {msg_id} already ingested, nothing to do")
        return 0

    raw = path.read_text(encoding="utf-8", errors="replace")
    jobs, errors = read_jsonl(raw)
    for e in errors:
        print(f"ERROR {path}: {e}", file=sys.stderr)
    if not jobs and not errors:
        if not msg_id:
            print(f"no jobs in {path}", file=sys.stderr)
            return 1
        record_seen(msg_id)
        print(f"WARNING: no jobs in {path}. Message {msg_id} recorded as processed so it is "
              "not retried; check that email by hand.", file=sys.stderr)
        return 0

    rows = read_inbox()
    known = {r["linkedin_job_id"] for r in rows}
    applied = applied_pairs()
    added = 0
    for j in jobs:
        jid = str(j["job_id"]).strip()
        if jid in known:
            print(f"  = {jid} already in inbox ({j.get('company')} – {j.get('title')})")
            continue
        status, notes = "new", ""
        if (j.get("company", "").lower(), j.get("title", "").lower()) in applied:
            status, notes = "skipped", "already in applications.csv"
        rows.append({
            "linkedin_job_id": jid, "alert_date": alert_date, "alert_message_id": msg_id,
            "alert_query": query, "title": j.get("title", ""), "company": j.get("company", ""),
            "location": j.get("location", ""),
            "easy_apply": "yes" if j.get("easy_apply") else "no",
            "actively_recruiting": "yes" if j.get("actively_recruiting") else "no",
            "linkedin_url": canonical_url(jid), "status": status, "notes": notes,
        })
        known.add(jid)
        added += 1
        print(f"  + {jid} [{status:8}] {j.get('company')} – {j.get('title')} – {j.get('location')}")
    write_inbox(rows)
    print(f"{added} new job(s) added, {len(jobs) - added} already known. Query: '{query}'")
    if errors:
        print(f"{len(errors)} bad line(s) skipped: fix {path} and run ingest again; "
              "the message was NOT recorded as processed.", file=sys.stderr)
        return 1
    record_seen(msg_id)
    return 0


def cmd_pending(_a: argparse.Namespace) -> int:
    rows = [r for r in read_inbox() if r["status"] == "new"]
    for r in rows:
        print(f"{r['linkedin_job_id']}\t{r['company']}\t{r['title']}\t{r['location']}\teasy_apply={r['easy_apply']}")
    print(f"{len(rows)} pending", file=sys.stderr)
    return 0


def cmd_set(a: argparse.Namespace) -> int:
    updates = {}
    for p in a.pairs:
        k, eq, v = p.partition("=")
        if not eq:
            sys.exit(f"expected key=value, got {p!r}")
        if k not in FIELDS or k == "linkedin_job_id":
            sys.exit(f"unknown field {k}; valid: {', '.join(f for f in FIELDS if f != 'linkedin_job_id')}")
        if k == "status" and v not in STATUSES:
            sys.exit(f"unknown status {v!r}; valid: {', '.join(STATUSES)}")
        updates[k] = v
    rows = read_inbox()
    for r in rows:
        if r["linkedin_job_id"] == a.job_id:
            r.update(updates)
            write_inbox(rows)
            print(f"updated {a.job_id}")
            return 0
    sys.exit(f"job {a.job_id} not in inbox")


def cmd_show(a: argparse.Namespace) -> int:
    rows = read_inbox()
    if a.status:
        rows = [r for r in rows if r["status"] == a.status]
    w = {"status": 13, "company": 22, "title": 32, "location": 30}
    print("  ".join(k.ljust(v) for k, v in w.items()) + "  easy  external_url")
    for r in rows:
        print("  ".join(r[k][:v].ljust(v) for k, v in w.items())
              + f"  {r['easy_apply']:4}  {r['external_url'] or '-'}")
    return 0


def cmd_seen(a: argparse.Namespace) -> int:
    if a.message_id in seen_messages():
        print("seen")
        return 0
    return 1


def main(argv: list[str]) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = parser.add_subparsers(dest="command", required=True)
    p = sub.add_parser("ingest", help="add the jobs listed in a .jsonl file")
    p.add_argument("file")
    p.add_argument("--message-id", default="", help="Gmail message id (recorded as processed)")
    p.add_argument("--alert-date", default="", help="YYYY-MM-DD (default: today)")
    p.add_argument("--query", default="", help="the alert's search keywords")
    p.set_defaults(func=cmd_ingest)
    p = sub.add_parser("seen", help="exit 0 and print 'seen' if MESSAGE_ID was already ingested")
    p.add_argument("message_id")
    p.set_defaults(func=cmd_seen)
    sub.add_parser("pending", help="list rows with status new").set_defaults(func=cmd_pending)
    p = sub.add_parser("set", help="update fields of one job, e.g. status=resolved external_url=...")
    p.add_argument("job_id")
    p.add_argument("pairs", nargs="+", metavar="key=value")
    p.set_defaults(func=cmd_set)
    p = sub.add_parser("show", help="print the inbox as a table")
    p.add_argument("status", nargs="?", choices=STATUSES)
    p.set_defaults(func=cmd_show)
    a = parser.parse_args(argv)
    return a.func(a)


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
