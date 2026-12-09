#!/usr/bin/env python3
"""Alert-email inbox: turns job-alert EMAILS (LinkedIn, Wellfound, any board) into a list of
jobs to look up on the employer's own site. It never contacts a job board: it only keeps
records of what Claude read in emails you already received.

Inbox file: data/alerts/inbox.csv (one row per job, deduplicated by source + board job id).

Commands
  ingest FILE.jsonl --source NAME --message-id ID [--alert-date YYYY-MM-DD] [--query "keywords"]
        NAME is the sender's short name (linkedin, wellfound, ...). FILE has one job per line
        (Claude writes it after reading the alert email):
            {"job_id": "1234567890", "title": "...", "company": "...", "location": "...",
             "easy_apply": false, "query": "alert keywords"}
        job_id is the board's own id when the email shows one in plain text; without it the
        key is made from company + title. easy_apply and query are optional (query overrides
        --query, for emails that group jobs under several alerts). An optional "drop_reason"
        (the reader's suggestion that the job clearly does not fit) goes into the notes; the
        job stays `new` until Claude confirms it with `set ... status=filtered`.
        New jobs are appended with status `new`. A job whose company + title (case and
        punctuation ignored) match an applications.csv row found in the last 183 days is a
        duplicate: it is saved as `skipped`, notes "same as tracker #N (<status>, <date>)".
        Exception: a match with a `board_only` row is not a duplicate: the job stays `new`
        with a note "board_only #N ...", for Claude to look up on the employer's site and,
        if found, to fill into row #N instead of adding one.
        Exception: if that row is `skipped` and the job's location differs from the row's
        location_remote, it stays `new` with a "same job?" note. A match with an older row,
        or (without a board id) with an earlier inbox row, keeps `new` and gets a note naming
        that row: Claude decides whether it is the same job. Such an inbox repeat gets its own
        key (…-2, …-3). The script does not judge location or work mode either: Claude sets
        `filtered` itself, with a reason in `notes`, using data/profile/profile.md. A known
        board job id is not added again. The message id is remembered so an email is never
        processed twice (see `seen`).
        A file with no jobs is still recorded as processed (with a warning), so the email is
        not retried forever. A line that is not valid JSON, has a bad job_id, or has neither
        a job_id nor company + title is reported and skipped; the valid lines are saved, the
        message is NOT recorded, and the exit code is 1: fix the file and run ingest again
        (already-saved jobs are not duplicated).
  seen MESSAGE_ID     exit 0 + print "seen" if that email was already ingested, else exit 1.
  pending [--board-only]
                      list rows with status `new` (jobs still to be found elsewhere), with
                      --board-only those with status `board_only` (still to be recorded).
  record JOB_ID reasoning=... fit_score=N
                      add a `board_only` job to data/applications.csv with status board_only and
                      mark the inbox row `promoted`, so it is recorded once. Company, title,
                      location and source come from the inbox; url is the row's board_url, else
                      "in the <Board> alert of <date>". A job the tracker already has (same URL,
                      or a duplicate as in `ingest`) is not added: its inbox row becomes
                      `skipped`, notes "same as tracker #N (<status>, <date>)".
  mark-run            record today as the day step 1b last ran (data/alerts/last_run.txt).
  ran-today           exit 0 + print "ran today" if step 1b ran today, else print the last
                      run date (or "never") and exit 1.
  set JOB_ID key=value [key=value ...]
                      update fields, e.g. external_url=... apply_channel=ashby status=resolved
  show [STATUS]       print the inbox (optionally only one status) as a table, notes last.

Statuses: new → resolved (found on the employer's site or ATS) / ambiguous (several matching
postings) / board_only (only on the job board: `record` it, the candidate opens it) / filtered (Claude: does
not fit the profile) / promoted (added to applications.csv) / skipped.

An inbox from before alert emails were generalised (data/linkedin/) is moved to data/alerts/
and its rows are upgraded the first time this script runs.
"""
from __future__ import annotations

import argparse
import csv
import json
import re
import sys
from datetime import date
from pathlib import Path

import tracker
from tracker import Index, same_as

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "data"
ALERTS = DATA / "alerts"
LEGACY = DATA / "linkedin"
INBOX = ALERTS / "inbox.csv"
SEEN = ALERTS / "processed_messages.txt"
LAST_RUN = ALERTS / "last_run.txt"
APPLICATIONS = DATA / "applications.csv"

FIELDS = [
    "job_id", "source", "alert_date", "alert_message_id", "alert_query", "title", "company",
    "location", "easy_apply", "board_url", "external_url", "apply_channel", "status", "notes",
]
STATUSES = ("new", "resolved", "ambiguous", "board_only", "filtered", "promoted", "skipped")
# Tracking-free public link built from a board's own job id, for the candidate to click.
# Claude does NOT fetch it. Boards not listed here get no board_url (never a link from an email).
BOARD_URLS = {"linkedin": "https://www.linkedin.com/jobs/view/{}/"}
BOARD_NAMES = {"linkedin": "LinkedIn"}  # else the source, capitalised


# ---------------------------------------------------------------- storage
def migrate_legacy() -> None:
    if LEGACY.is_dir() and ALERTS.exists():
        sys.exit(f"both {LEGACY} (old inbox) and {ALERTS} exist: move the old files into "
                 f"{ALERTS} (or delete {LEGACY} if it holds nothing you need), then run again")
    if LEGACY.is_dir():
        LEGACY.rename(ALERTS)
        print(f"moved {LEGACY} to {ALERTS}", file=sys.stderr)


def upgrade(r: dict) -> dict:
    """A row written before alert emails were generalised (LinkedIn only)."""
    if r.get("job_id") or "linkedin_job_id" not in r:
        return r
    r = dict(r, job_id=f"linkedin:{r['linkedin_job_id']}", source="linkedin",
             board_url=r.get("linkedin_url", ""))
    if r.get("status") == "linkedin_only":
        r["status"] = "board_only"
    return r


def read_inbox() -> list[dict]:
    if not INBOX.exists():
        return []
    with INBOX.open(newline="", encoding="utf-8") as f:
        return [upgrade(r) for r in csv.DictReader(f)]


def write_inbox(rows: list[dict]) -> None:
    INBOX.parent.mkdir(parents=True, exist_ok=True)
    with INBOX.open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=FIELDS)
        w.writeheader()
        for r in rows:
            w.writerow({k: r.get(k, "") for k in FIELDS})


def tracker_index() -> Index:
    if not APPLICATIONS.exists():
        return Index([])
    with APPLICATIONS.open(newline="", encoding="utf-8") as f:
        return Index(list(csv.DictReader(f)))


def seen_messages() -> set[str]:
    return set(SEEN.read_text().split()) if SEEN.exists() else set()


def record_seen(msg_id: str) -> None:
    if msg_id:
        SEEN.parent.mkdir(parents=True, exist_ok=True)
        with SEEN.open("a") as f:
            f.write(msg_id + "\n")


# ---------------------------------------------------------------- commands
def slug(text: str) -> str:
    return re.sub(r"[\W_]+", "-", text.casefold()).strip("-")


def read_jsonl(raw: str) -> tuple[list[dict], list[str]]:
    """Valid jobs (with a `key`), plus one error message per bad line."""
    jobs, errors = [], []
    for n, line in enumerate(raw.splitlines(), 1):
        if not line.strip():
            continue
        try:
            job = json.loads(line)
        except json.JSONDecodeError as e:
            errors.append(f"line {n}: not valid JSON ({e.msg})")
            continue
        if not isinstance(job, dict):
            errors.append(f"line {n}: not a JSON object")
            continue
        for k in ("title", "company", "location", "query"):
            job[k] = str(job.get(k) or "").strip()
        jid = str(job.get("job_id") or "").strip()
        if jid and not re.fullmatch(r"[\w.-]+", jid):
            errors.append(f"line {n}: job_id {jid!r} has characters other than letters, digits, . _ -")
            continue
        if not jid and not (job["company"] and job["title"]):
            errors.append(f"line {n}: needs a job_id, or a company and a title")
            continue
        key = jid or slug(f"{job['company']} {job['title']}")
        if not key:
            errors.append(f"line {n}: company and title have no letters or digits")
            continue
        job["job_id"], job["key"] = jid, key
        jobs.append(job)
    return jobs, errors


def cmd_ingest(a: argparse.Namespace) -> int:
    path, msg_id, query, source = Path(a.file), a.message_id, a.query, slug(a.source)
    alert_date = a.alert_date or date.today().isoformat()
    if not source:
        print("--source must name the sender, e.g. linkedin or wellfound", file=sys.stderr)
        return 1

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
    before = len(rows)
    known = {r["job_id"] for r in rows}
    tracked = tracker_index()
    in_this_email: dict[str, int] = {}
    added = duplicates = 0
    for j in jobs:
        key = f"{source}:{j['key']}"
        notes = []
        if j["job_id"]:
            if key in known:
                print(f"  = {key} already in inbox ({j['company']} – {j['title']})")
                continue
        else:
            same = [i for i, r in enumerate(rows) if r["source"] == source
                    and r["company"].casefold() == j["company"].casefold()
                    and r["title"].casefold() == j["title"].casefold()]
            in_this_email[key] = n = in_this_email.get(key, 0) + 1
            if msg_id and sum(1 for i in same if i < before and rows[i]["alert_message_id"] == msg_id) >= n:
                print(f"  = {key} already saved from this email ({j['company']} – {j['title']})")
                continue
            if same:
                prev = rows[same[-1]]
                notes.append(f"same company + title as inbox row {prev['job_id']} "
                             f"({prev['status']}, {prev['location'] or 'no location'}): same job?")
            base, i = key, 1
            while key in known:
                i += 1
                key = f"{base}-{i}"
        status = "new"
        dup, match = tracked.duplicate(j["company"], j["title"], j["location"])
        if dup:
            status, notes = "skipped", [same_as(dup)]
            duplicates += 1
        elif match and match.get("status") == "board_only":
            notes.append(f"board_only #{match.get('id', '?')} ({match.get('date_found', '')}, "
                         f"{match.get('location_remote', '') or 'no location'}, {match.get('url', '')}): "
                         "same job; find it on the employer's site and, if found, fill that row, "
                         "add no new one")
        elif match:
            notes.append(f"same company + title as applications.csv id {match.get('id', '?')} "
                         f"({match.get('status', '')}, {match.get('date_found', '')}, "
                         f"{match.get('location_remote', '') or 'no location'}, {match.get('url', '')}): same job?")
        drop = str(j.get("drop_reason") or "").strip()
        if drop and status == "new":
            notes.append(f"reader suggests filtered: {drop}")
        notes = "; ".join(notes)
        board_url = BOARD_URLS[source].format(j["job_id"]) if j["job_id"] and source in BOARD_URLS else ""
        rows.append({
            "job_id": key, "source": source, "alert_date": alert_date, "alert_message_id": msg_id,
            "alert_query": j["query"] or query, "title": j["title"], "company": j["company"],
            "location": j["location"], "easy_apply": "yes" if j.get("easy_apply") else "no",
            "board_url": board_url, "status": status, "notes": notes,
        })
        known.add(key)
        added += 1
        mark = "~" if dup else "+"
        print(f"  {mark} {key} {j['company']} – {j['title']} – {j['location']}" + (f"  [{notes}]" if notes else ""))
    write_inbox(rows)
    print(f"{added} job(s) added ({duplicates} skipped as duplicates of a recent tracker row), "
          f"{len(jobs) - added} already known.")
    if errors:
        print(f"{len(errors)} bad line(s) skipped: fix {path} and run ingest again; "
              "the message was NOT recorded as processed.", file=sys.stderr)
        return 1
    record_seen(msg_id)
    return 0


def cmd_pending(a: argparse.Namespace) -> int:
    status = "board_only" if a.board_only else "new"
    rows = [r for r in read_inbox() if r["status"] == status]
    for r in rows:
        print("\t".join([r["job_id"], r["company"], r["title"], r["location"],
                         f"easy_apply={r['easy_apply']}", r["notes"]]).rstrip())
    print(f"{len(rows)} {'board_only' if a.board_only else 'pending'}", file=sys.stderr)
    return 0


def cmd_record(a: argparse.Namespace) -> int:
    given = dict(p.partition("=")[::2] for p in a.pairs)
    if set(given) != {"reasoning", "fit_score"} or not all(v.strip() for v in given.values()):
        sys.exit("record takes reasoning=... and fit_score=N, both filled")
    rows = read_inbox()
    r = next((r for r in rows if r["job_id"] == a.job_id), None)
    if r is None:
        sys.exit(f"job {a.job_id} not in inbox")
    if r["status"] != "board_only":
        sys.exit(f"job {a.job_id} is {r['status']}, not board_only: nothing to record")
    board = BOARD_NAMES.get(r["source"], r["source"].capitalize())
    url = r["board_url"] or f"in the {board} alert of {r['alert_date']}"
    tracked = tracker_index()
    dup, match = tracked.duplicate(r["company"], r["title"], r["location"])
    dup = tracked.by_url(url) or dup or (match if match and match.get("status") == "board_only" else None)
    if dup:
        r["status"], r["notes"] = "skipped", same_as(dup)
        write_inbox(rows)
        print(f"not added, {same_as(dup)}: {r['company']} | {r['title']}")
        return 0
    code = tracker.main(["add", f"company={r['company']}", f"role={r['title']}", f"url={url}",
                         f"source={r['source']}-alert", f"location_remote={r['location']}",
                         "status=board_only"] + [f"{k}={v}" for k, v in given.items()])
    if code == 0:
        r["status"] = "promoted"
        write_inbox(rows)
    return code


def cmd_set(a: argparse.Namespace) -> int:
    updates = {}
    for p in a.pairs:
        k, eq, v = p.partition("=")
        if not eq:
            sys.exit(f"expected key=value, got {p!r}")
        if k not in FIELDS or k in ("job_id", "source"):
            sys.exit(f"unknown field {k}; valid: {', '.join(f for f in FIELDS if f not in ('job_id', 'source'))}")
        if k == "status" and v not in STATUSES:
            sys.exit(f"unknown status {v!r}; valid: {', '.join(STATUSES)}")
        updates[k] = v
    rows = read_inbox()
    for r in rows:
        if r["job_id"] == a.job_id:
            r.update(updates)
            write_inbox(rows)
            print(f"updated {a.job_id}")
            return 0
    sys.exit(f"job {a.job_id} not in inbox")


def cmd_show(a: argparse.Namespace) -> int:
    rows = read_inbox()
    if a.status:
        rows = [r for r in rows if r["status"] == a.status]
    w = {"status": 11, "company": 22, "title": 32, "location": 24}
    print("  ".join(k.ljust(v) for k, v in w.items()) + "  job_id  link (external, else board)  notes")
    for r in rows:
        print(("  ".join(r[k][:v].ljust(v) for k, v in w.items())
               + f"  {r['job_id']}  {r['external_url'] or r['board_url'] or '-'}  {r['notes']}").rstrip())
    return 0


def cmd_seen(a: argparse.Namespace) -> int:
    if a.message_id in seen_messages():
        print("seen")
        return 0
    return 1


def cmd_mark_run(_a: argparse.Namespace) -> int:
    ALERTS.mkdir(parents=True, exist_ok=True)
    LAST_RUN.write_text(date.today().isoformat() + "\n")
    return 0


def cmd_ran_today(_a: argparse.Namespace) -> int:
    last = LAST_RUN.read_text().strip() if LAST_RUN.exists() else ""
    if last == date.today().isoformat():
        print("ran today")
        return 0
    print(f"last run: {last or 'never'}")
    return 1


def main(argv: list[str]) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = parser.add_subparsers(dest="command", required=True)
    p = sub.add_parser("ingest", help="add the jobs listed in a .jsonl file")
    p.add_argument("file")
    p.add_argument("--source", required=True, help="the sender's short name, e.g. linkedin, wellfound")
    p.add_argument("--message-id", default="", help="Gmail message id (recorded as processed)")
    p.add_argument("--alert-date", default="", help="YYYY-MM-DD (default: today)")
    p.add_argument("--query", default="", help="the alert's search keywords")
    p.set_defaults(func=cmd_ingest)
    p = sub.add_parser("seen", help="exit 0 and print 'seen' if MESSAGE_ID was already ingested")
    p.add_argument("message_id")
    p.set_defaults(func=cmd_seen)
    p = sub.add_parser("pending", help="list rows with status new")
    p.add_argument("--board-only", action="store_true", help="list rows with status board_only instead")
    p.set_defaults(func=cmd_pending)
    p = sub.add_parser("record", help="add a board_only job to applications.csv, once")
    p.add_argument("job_id", help="as `pending --board-only` prints it")
    p.add_argument("pairs", nargs="+", metavar="key=value", help="reasoning=... fit_score=N")
    p.set_defaults(func=cmd_record)
    sub.add_parser("mark-run", help="record that step 1b ran today").set_defaults(func=cmd_mark_run)
    sub.add_parser("ran-today", help="exit 0 if step 1b ran today").set_defaults(func=cmd_ran_today)
    p = sub.add_parser("set", help="update fields of one job, e.g. status=resolved external_url=...")
    p.add_argument("job_id", help="as `pending` or `show` prints it, e.g. linkedin:1234567890")
    p.add_argument("pairs", nargs="+", metavar="key=value")
    p.set_defaults(func=cmd_set)
    p = sub.add_parser("show", help="print the inbox as a table")
    p.add_argument("status", nargs="?", choices=STATUSES)
    p.set_defaults(func=cmd_show)
    a = parser.parse_args(argv)
    migrate_legacy()
    return a.func(a)


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
