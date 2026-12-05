#!/usr/bin/env python3
"""LinkedIn job-alert inbox: turns LinkedIn alert EMAILS into a list of jobs to look up
elsewhere. It never contacts LinkedIn: it only reads text you already received by email.

Inbox file: data/linkedin/inbox.csv (one row per LinkedIn job id, deduplicated).

Commands
  ingest FILE [--message-id ID] [--alert-date YYYY-MM-DD]
        FILE is either
          * the plain-text body of a LinkedIn alert email (as Gmail returns it, or a saved
            .txt / .eml), parsed automatically, or
          * a .jsonl file with one job per line:
            {"job_id": "4497847655", "title": "...", "company": "...", "location": "...",
             "easy_apply": false, "actively_recruiting": true}
        New jobs are appended with status `new` (or `filtered` if they hit a hard filter).
        Already-seen job ids are skipped. The message id is remembered so an email is never
        processed twice (see `seen`).
  seen MESSAGE_ID     exit 0 + print "seen" if that email was already ingested, else exit 1.
  pending             list rows with status `new` (jobs still to be found elsewhere).
  set JOB_ID key=value [key=value ...]
                      update fields, e.g. external_url=... apply_channel=ashby status=resolved
  show [STATUS]       print the inbox (optionally only one status) as a table.

Statuses: new → resolved (found off LinkedIn) / ambiguous (several matching postings) /
linkedin_only (only on LinkedIn: the candidate opens it) / filtered (hard filter, e.g.
US-only) / promoted (added to applications.csv) / skipped.
"""
from __future__ import annotations

import csv
import json
import re
import sys
from datetime import date
from email import message_from_string, policy
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "data"
INBOX = DATA / "linkedin" / "inbox.csv"
SEEN = DATA / "linkedin" / "processed_messages.txt"
APPLICATIONS = DATA / "applications.csv"
LOCAL_CITIES_FILE = DATA / "linkedin" / "local_cities.txt"

FIELDS = [
    "linkedin_job_id", "alert_date", "alert_message_id", "alert_query", "title", "company",
    "location", "remote_scope", "easy_apply", "actively_recruiting", "linkedin_url",
    "external_url", "apply_channel", "status", "notes",
]

JOB_URL = re.compile(r"https?://(?:[a-z]{2,3}\.)?linkedin\.com/(?:comm/)?jobs/view/(\d+)")
ANY_URL = re.compile(r"<?(https?://[^\s>]+)>?")

# Cities where some on-site days are acceptable (see profile.md), one per line, lowercase.
LOCAL_ONSITE = tuple(
    l.strip().lower() for l in (LOCAL_CITIES_FILE.read_text().splitlines() if LOCAL_CITIES_FILE.exists() else [])
    if l.strip() and not l.startswith("#"))
US_STATES = set(
    "AL AK AZ AR CA CO CT DE FL GA HI ID IL IN IA KS KY LA ME MD MA MI MN MS MO MT NE NV NH NJ "
    "NM NY NC ND OH OK OR PA RI SC SD TN TX UT VT VA WA WV WI WY DC".split()
)
US_WORDS = ("united states", "usa", "u.s.", "us only", "north america")
EU_WORDS = (
    "europe", "european", "emea", "eu ", "(eu)", "worldwide", "anywhere", "global",
    "spain", "france", "germany", "netherlands", "portugal", "italy", "ireland", "belgium",
    "austria", "switzerland", "poland", "croatia", "sweden", "denmark", "finland", "norway",
    "czech", "greece", "romania", "estonia", "lithuania", "latvia", "luxembourg", "united kingdom", "uk",
)


# ---------------------------------------------------------------- parsing
def canonical_url(job_id: str) -> str:
    """Tracking-free public link, for the candidate to click. Claude does NOT fetch it."""
    return f"https://www.linkedin.com/jobs/view/{job_id}/"


def email_text(raw: str) -> str:
    """Accept a full .eml or a plain body; return plain text."""
    if raw.lstrip().lower().startswith(("received:", "delivered-to:", "return-path:", "mime-version:")):
        msg = message_from_string(raw, policy=policy.default)
        part = msg.get_body(preferencelist=("plain", "html"))
        if part is not None:
            raw = part.get_content()
    return raw


def parse_alert(raw: str) -> tuple[list[dict], str]:
    """Parse a LinkedIn alert digest.

    Layout (plain text): every piece of text is followed by the link it belongs to, e.g.
        [image: Company]            <.../jobs/view/ID/...>
        Job title                   <.../jobs/view/ID/...>
        Company · Location          (Actively recruiting / Easy Apply)  <.../jobs/view/ID/...>
    So each text chunk is assigned to the job id of the next link.
    """
    text = email_text(raw)
    m = re.search(r"alert for\s*[“\"]\*?([^”\"*]+)\*?[”\"]", text)
    query = m.group(1).strip() if m else ""

    jobs: dict[str, list[str]] = {}
    order: list[str] = []
    buffer: list[str] = []
    for line in text.splitlines():
        url_m = ANY_URL.search(line)
        if url_m and ("http" in line) and line.strip().startswith(("<", "http")):
            jm = JOB_URL.search(url_m.group(1))
            if jm:
                jid = jm.group(1)
                if jid not in jobs:
                    jobs[jid] = []
                    order.append(jid)
                jobs[jid].extend(buffer)
            buffer = []
            continue
        s = line.strip().replace("͏", "").strip()
        if s:
            buffer.append(s)

    out = []
    for jid in order:
        chunks = jobs[jid]
        company, title, location = "", "", ""
        flags = set()
        rest = []
        for c in chunks:
            if c.startswith("[image:"):
                name = c[len("[image:"):].rstrip("]").strip()
                if name.lower() == "easy apply":
                    flags.add("easy_apply")
                elif not company:
                    company = name
                continue
            if c.rstrip("]") == "" or c.endswith("]") and c.startswith("["):
                continue
            low = c.lower()
            if low == "easy apply":
                flags.add("easy_apply")
            elif low == "actively recruiting":
                flags.add("actively_recruiting")
            elif " · " in c:
                comp, _, loc = c.partition(" · ")
                company = company or comp.strip()
                location = loc.strip()
            else:
                rest.append(c)
        title = rest[0] if rest else ""
        out.append({
            "job_id": jid, "title": title, "company": company, "location": location,
            "easy_apply": "easy_apply" in flags,
            "actively_recruiting": "actively_recruiting" in flags,
        })
    return out, query


def remote_scope(location: str, title: str = "") -> str:
    """eu_ok | us_only | unclear | local_onsite | not_remote  (heuristic; Claude verifies on the real ad).

    local_onsite = not remote but in a city from data/linkedin/local_cities.txt, where some on-site
    days are acceptable (see profile.md). US-only remote is in scope as B2B (see profile.md).
    """
    loc = location.lower()

    def has(words) -> bool:
        return any(re.search(r"(?<![a-z])" + re.escape(w.strip(" ()")) + r"(?![a-z])", loc) for w in words)

    remote = "remote" in loc or "remote" in title.lower()
    if not remote:
        return "local_onsite" if has(LOCAL_ONSITE) else "not_remote"
    if has(EU_WORDS):
        return "eu_ok"
    if has(US_WORDS):
        return "us_only"
    m = re.search(r",\s*([A-Z]{2})\b", location)
    if m and m.group(1) in US_STATES:
        return "us_only"
    return "unclear"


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
def cmd_ingest(args: list[str]) -> None:
    if not args:
        sys.exit("usage: ingest FILE [--message-id ID] [--alert-date YYYY-MM-DD]")
    path = Path(args[0])
    opts = dict(zip(args[1::2], args[2::2]))
    msg_id = opts.get("--message-id", "")
    alert_date = opts.get("--alert-date", date.today().isoformat())

    if msg_id and msg_id in seen_messages():
        print(f"message {msg_id} already ingested, nothing to do")
        return

    raw = path.read_text(encoding="utf-8", errors="replace")
    if path.suffix == ".jsonl":
        jobs = [json.loads(l) for l in raw.splitlines() if l.strip()]
        query = opts.get("--query", "")
    else:
        jobs, query = parse_alert(raw)
    if not jobs:
        sys.exit("no jobs found: is this a LinkedIn job alert?")

    rows = read_inbox()
    known = {r["linkedin_job_id"] for r in rows}
    applied = applied_pairs()
    added = 0
    for j in jobs:
        jid = str(j["job_id"])
        if jid in known:
            print(f"  = {jid} already in inbox ({j.get('company')} – {j.get('title')})")
            continue
        scope = remote_scope(j.get("location", ""), j.get("title", ""))
        status, notes = "new", ""
        if scope == "not_remote":
            status, notes = "filtered", "not remote and not in a local city (local_cities.txt)"
        elif scope == "us_only":
            notes = "US-only remote: in scope as B2B; check legal filters (citizenship, clearance, W-2 only) on the real ad"
        elif scope == "local_onsite":
            notes = "on-site/hybrid near home: check on-site days against profile.md"
        if (j.get("company", "").lower(), j.get("title", "").lower()) in applied:
            status, notes = "skipped", "already in applications.csv"
        rows.append({
            "linkedin_job_id": jid, "alert_date": alert_date, "alert_message_id": msg_id,
            "alert_query": query, "title": j.get("title", ""), "company": j.get("company", ""),
            "location": j.get("location", ""), "remote_scope": scope,
            "easy_apply": "yes" if j.get("easy_apply") else "no",
            "actively_recruiting": "yes" if j.get("actively_recruiting") else "no",
            "linkedin_url": canonical_url(jid), "status": status, "notes": notes,
        })
        known.add(jid)
        added += 1
        print(f"  + {jid} [{status:8}] {j.get('company')} – {j.get('title')} – {j.get('location')}")
    write_inbox(rows)
    if msg_id:
        with SEEN.open("a") as f:
            f.write(msg_id + "\n")
    print(f"{added} new job(s) added, {len(jobs) - added} already known. Query: '{query}'")


def cmd_pending(_args) -> None:
    rows = [r for r in read_inbox() if r["status"] == "new"]
    for r in rows:
        print(f"{r['linkedin_job_id']}\t{r['company']}\t{r['title']}\t{r['location']}\teasy_apply={r['easy_apply']}")
    print(f"{len(rows)} pending", file=sys.stderr)


def cmd_set(args: list[str]) -> None:
    if len(args) < 2:
        sys.exit("usage: set JOB_ID key=value ...")
    jid, pairs = args[0], args[1:]
    rows = read_inbox()
    for r in rows:
        if r["linkedin_job_id"] == jid:
            for p in pairs:
                k, _, v = p.partition("=")
                if k not in FIELDS:
                    sys.exit(f"unknown field {k}; valid: {', '.join(FIELDS)}")
                r[k] = v
            write_inbox(rows)
            print(f"updated {jid}")
            return
    sys.exit(f"job {jid} not in inbox")


def cmd_show(args: list[str]) -> None:
    rows = read_inbox()
    if args:
        rows = [r for r in rows if r["status"] == args[0]]
    w = {"status": 13, "company": 22, "title": 32, "location": 30, "remote_scope": 10}
    print("  ".join(k.ljust(v) for k, v in w.items()) + "  easy  external_url")
    for r in rows:
        print("  ".join(r[k][:v].ljust(v) for k, v in w.items())
              + f"  {r['easy_apply']:4}  {r['external_url'] or '-'}")


def cmd_seen(args: list[str]) -> None:
    if args and args[0] in seen_messages():
        print("seen")
        sys.exit(0)
    sys.exit(1)


if __name__ == "__main__":
    cmds = {"ingest": cmd_ingest, "pending": cmd_pending, "set": cmd_set,
            "show": cmd_show, "seen": cmd_seen}
    if len(sys.argv) < 2 or sys.argv[1] not in cmds:
        print(__doc__)
        sys.exit(1)
    cmds[sys.argv[1]](sys.argv[2:])
