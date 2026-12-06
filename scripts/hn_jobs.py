#!/usr/bin/env python3
"""Job posts from the latest Hacker News "Ask HN: Who is hiring?" thread, as compact JSONL.

Usage
  scripts/hn_jobs.py [--remote] [--include WORD ...] [--title TEXT ...] [--chars N] [--thread ID]

  --remote        keep posts that say REMOTE (and not "no remote" / "not remote")
  --include WORD  keep posts that mention WORD anywhere (whole word, case ignored); repeat for
                  alternatives, e.g. --include Europe --include EU --include EMEA --include worldwide
  --title TEXT    keep posts that contain TEXT (case ignored); repeat for alternatives
  --chars N       length of the text excerpt per post (default 600)
  --thread ID     a specific thread instead of the latest one
  --from-file F   read a saved thread (the HN Algolia items JSON) instead of the network (tests)

Each output line: {"company", "role", "header", "url", "remote", "posted", "links", "text",
"source": "hn"}. "header" is the post's first line ("Company | Role | Location | REMOTE ..."
by the thread's convention); "role" is a guess from it. "url" is the post on news.ycombinator.com;
"links" are the links inside the post (careers pages, application forms).
Uses the public HN Algolia API (hn.algolia.com); one request for the thread search and one for
all of its posts.
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path
from urllib.error import URLError

sys.path.insert(0, str(Path(__file__).resolve().parent))
from webtext import fetch_json, html_to_text, links_in  # noqa: E402

SEARCH = "https://hn.algolia.com/api/v1/search_by_date?tags=story,author_whoishiring&hitsPerPage=10"
ITEM = "https://hn.algolia.com/api/v1/items/{id}"
REMOTE = re.compile(r"\bremote\b", re.I)
NOT_REMOTE = re.compile(r"\b(no|not|non)[\s-]+remote\b", re.I)


def latest_thread() -> str:
    for hit in fetch_json(SEARCH).get("hits", []):
        if (hit.get("title") or "").lower().startswith("ask hn: who is hiring"):
            return str(hit["objectID"])
    raise ValueError("no 'Ask HN: Who is hiring?' thread found")


def post(c: dict, chars: int) -> dict:
    html = c.get("text") or ""
    text = html_to_text(html)
    header = text.split("\n", 1)[0].strip()[:200]
    parts = [p.strip() for p in header.split("|")]
    return {
        "company": parts[0] if parts else "",
        "role": parts[1] if len(parts) > 1 else "",
        "header": header,
        "url": f"https://news.ycombinator.com/item?id={c.get('id')}",
        "remote": bool(REMOTE.search(text)) and not NOT_REMOTE.search(text),
        "posted": (c.get("created_at") or "")[:10],
        "links": links_in(html),
        "text": text[:chars] + ("…" if len(text) > chars else ""),
        "source": "hn",
        "_full": text,
    }


def keep(p: dict, a: argparse.Namespace) -> bool:
    full = p["_full"]
    if a.remote and not p["remote"]:
        return False
    if a.include and not any(re.search(r"(?<!\w)" + re.escape(w) + r"(?!\w)", full, re.I) for w in a.include):
        return False
    if a.title and not any(t.lower() in full.lower() for t in a.title):
        return False
    return True


def main(argv: list[str]) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--remote", action="store_true")
    parser.add_argument("--include", action="append", default=[], metavar="WORD")
    parser.add_argument("--title", action="append", default=[], metavar="TEXT")
    parser.add_argument("--chars", type=int, default=600)
    parser.add_argument("--thread", default="")
    parser.add_argument("--from-file", default="", metavar="FILE")
    a = parser.parse_args(argv)
    try:
        if a.from_file:
            thread = json.loads(Path(a.from_file).read_text(encoding="utf-8"))
        else:
            thread = fetch_json(ITEM.format(id=a.thread or latest_thread()))
    except (ValueError, OSError, URLError) as e:
        print(f"FAILED: {e}", file=sys.stderr)
        return 1
    posts = [post(c, a.chars) for c in thread.get("children", []) if c.get("text")]
    kept = [p for p in posts if keep(p, a)]
    for p in kept:
        p.pop("_full")
        sys.stdout.write(json.dumps(p, ensure_ascii=False) + "\n")
    print(f"{thread.get('title', 'thread')} ({thread.get('id')}): {len(posts)} posts, {len(kept)} kept",
          file=sys.stderr)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
