"""Shared helpers for ats_jobs.py, hn_jobs.py and snapshot_ad.py: fetch a URL, HTML to text.

Standard library only. Never used for LinkedIn: fetch() refuses linkedin.com (see CLAUDE.md).
"""
from __future__ import annotations

import json
import re
from html import unescape
from html.parser import HTMLParser
from urllib.parse import urlsplit
from urllib.request import HTTPRedirectHandler, Request, build_opener

USER_AGENT = "job-search-claude/1.0 (+https://github.com/mjordanic/job-search-claude)"
TIMEOUT = 30


def is_linkedin(url: str) -> bool:
    host = (urlsplit(url).hostname or "").lower()
    return host in ("linkedin.com", "lnkd.in") or host.endswith(".linkedin.com")


class LinkedInRefused(ValueError):
    pass


def check_url(url: str) -> None:
    if not url.lower().startswith(("http://", "https://")):
        raise ValueError(f"not an http(s) URL: {url}")
    if is_linkedin(url):
        raise LinkedInRefused(f"refusing to fetch LinkedIn {url} (CLAUDE.md: never access linkedin.com)")


class _CheckedRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        check_url(newurl)
        return super().redirect_request(req, fp, code, msg, headers, newurl)


def fetch(url: str) -> bytes:
    check_url(url)
    req = Request(url, headers={"User-Agent": USER_AGENT, "Accept": "application/json, text/html;q=0.9, */*;q=0.5"})
    with build_opener(_CheckedRedirect).open(req, timeout=TIMEOUT) as resp:  # noqa: S310 (http(s) checked)
        return resp.read()


def fetch_json(url: str):
    return json.loads(fetch(url).decode("utf-8"))


BLOCK = {"p", "div", "br", "li", "ul", "ol", "h1", "h2", "h3", "h4", "h5", "h6", "tr", "table",
         "section", "article", "header", "pre", "blockquote", "dd", "dt"}
SKIP = {"script", "style", "noscript", "svg", "nav", "head", "template", "iframe", "form", "button",
        "footer"}


class _Text(HTMLParser):
    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.out: list[str] = []
        self.skip = 0

    def handle_starttag(self, tag, attrs):
        if tag == "body":
            self.skip = 0
        elif tag in SKIP:
            self.skip += 1
        elif tag in BLOCK:
            self.out.append("\n")
            if tag == "li":
                self.out.append("- ")
            elif tag in ("h1", "h2", "h3", "h4"):
                self.out.append("#" * int(tag[1]) + " ")

    def handle_startendtag(self, tag, attrs):
        if tag == "br":
            self.out.append("\n")

    def handle_endtag(self, tag):
        if tag in SKIP:
            self.skip = max(0, self.skip - 1)
        elif tag in BLOCK:
            self.out.append("\n")

    def handle_data(self, data):
        if not self.skip:
            self.out.append(data)


def html_to_text(html: str) -> str:
    """Readable plain text: block tags become line breaks, list items "- ", headings "#"."""
    p = _Text()
    p.feed(html)
    p.close()
    text = "".join(p.out).replace("\xa0", " ")
    lines = [re.sub(r"[ \t]+", " ", line).strip() for line in text.splitlines()]
    text = "\n".join(lines)
    return re.sub(r"\n{3,}", "\n\n", text).strip()


def links_in(html: str) -> list[str]:
    """http(s) hrefs in an HTML fragment, in order, without duplicates."""
    found = (unescape(u) for u in re.findall(r'href="([^"]+)"', html or ""))
    return list(dict.fromkeys(u for u in found if u.lower().startswith(("http://", "https://"))))
