#!/usr/bin/env python3
"""Every job post in the latest Hacker News "Ask HN: Who is hiring?" thread, as compact JSONL.

Usage
  scripts/hn_jobs.py

  --from-file F   read a saved thread (the HN Algolia items JSON) instead of the network (tests)

This is a fetcher, not a filter: it prints every top-level post that has text and does not
judge titles, remoteness or region. Claude reads the list and decides what fits the profile.
Each output line: {"url", "posted", "text", "links", "source": "hn"}. "url" is the post on
news.ycombinator.com; "text" is the whole post as plain text (by the thread's convention its
first line is "Company | Role | Location | REMOTE ..."); "links" are the links inside the post
(careers pages, application forms), in full where HN shortens the link text.
Uses the public HN Algolia API (hn.algolia.com); one request for the thread search and one for
all of its posts.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from urllib.error import URLError

sys.path.insert(0, str(Path(__file__).resolve().parent))
from webtext import fetch_json, html_to_text, links_in  # noqa: E402

SEARCH = "https://hn.algolia.com/api/v1/search_by_date?tags=story,author_whoishiring&hitsPerPage=10"
ITEM = "https://hn.algolia.com/api/v1/items/{id}"


def latest_thread() -> str:
    for hit in fetch_json(SEARCH).get("hits", []):
        if (hit.get("title") or "").lower().startswith("ask hn: who is hiring"):
            return str(hit["objectID"])
    raise ValueError("no 'Ask HN: Who is hiring?' thread found")


def post(c: dict) -> dict:
    html = c.get("text") or ""
    return {
        "url": f"https://news.ycombinator.com/item?id={c.get('id')}",
        "posted": (c.get("created_at") or "")[:10],
        "text": html_to_text(html),
        "links": links_in(html),
        "source": "hn",
    }


def main(argv: list[str]) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--from-file", default="", metavar="FILE")
    a = parser.parse_args(argv)
    try:
        if a.from_file:
            thread = json.loads(Path(a.from_file).read_text(encoding="utf-8"))
        else:
            thread = fetch_json(ITEM.format(id=latest_thread()))
    except (ValueError, OSError, URLError) as e:
        print(f"FAILED: {e}", file=sys.stderr)
        return 1
    posts = [post(c) for c in thread.get("children", []) if c.get("text")]
    for p in posts:
        sys.stdout.write(json.dumps(p, ensure_ascii=False) + "\n")
    print(f"{thread.get('title', 'thread')} ({thread.get('id')}): {len(posts)} posts", file=sys.stderr)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
