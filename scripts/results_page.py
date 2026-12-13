#!/usr/bin/env python3
"""The results page of one search, made from data/applications.csv and opened in the browser.

  python3 scripts/results_page.py [--date YYYY-MM-DD] [--out PATH] [--no-open]

The page holds the tracker rows found on that date (default: today): the jobs whose ad was read
(shortlisted and skipped), best score first, then the board_only ones. It only reads the tracker:
no ad is opened, nothing is searched or scored again, and nothing goes over the network. The file
(default data/reports/results-YYYY-MM-DD.html) is self-contained and has no server behind it: its
Prepare documents buttons and feedback box build a message that the user copies and pastes into Claude.
"""
from __future__ import annotations

import argparse
import html
import platform
import shutil
import subprocess
import sys
from datetime import date
from pathlib import Path

import tracker

# (column, heading)
READ_COLUMNS = (("prepare", "Prepare"), ("id", "#"), ("company", "Company"), ("role", "Role"), ("score", "Score"),
                ("recommendation", "Recommendation"), ("reasoning", "Reasoning"), ("summary", "Summary"),
                ("requirements", "Requirements"))
# only the columns with a value in some board_only row are shown
BOARD_COLUMNS = (("id", "#"), ("company", "Company"), ("role", "Role"), ("score", "Score"),
                 ("location_remote", "Location"), ("salary", "Salary"), ("date_posted", "Posted"),
                 ("source", "Source"), ("reasoning", "Reasoning"), ("summary", "Summary"),
                 ("requirements", "Requirements"), ("notes", "Notes"), ("where", "Where to find it"))
LONG_COLUMNS = ("reasoning", "summary", "requirements", "notes")

STYLE = """
:root { color-scheme: light dark; --bg: #f6f7f9; --panel: #fff; --text: #1b1f24; --dim: #5c6670;
  --line: #d8dde3; --accent: #1f6feb; --on-accent: #fff; --good: #1a7f37; }
@media (prefers-color-scheme: dark) {
  :root { --bg: #111418; --panel: #191e24; --text: #e6e9ed; --dim: #9aa4af; --line: #303842;
    --accent: #4c8dff; --on-accent: #0b0d10; --good: #4ac26b; }
}
* { box-sizing: border-box; }
[hidden] { display: none !important; }
body { margin: 0; padding: 1.5rem; background: var(--bg); color: var(--text);
  font: 14px/1.45 system-ui, -apple-system, "Segoe UI", sans-serif; }
h1 { margin: 0 0 .25rem; font-size: 1.5rem; }
h2 { margin: 2rem 0 .5rem; font-size: 1.15rem; }
p { margin: .25rem 0; max-width: 60rem; }
.dim { color: var(--dim); }
a { color: var(--accent); }
.scroll { overflow-x: auto; background: var(--panel); border: 1px solid var(--line); }
table { width: max-content; min-width: 100%; border-collapse: collapse; }
th, td { padding: .55rem .7rem; text-align: left; vertical-align: top; border-bottom: 1px solid var(--line); }
th { color: var(--dim); font-weight: 600; white-space: nowrap; }
td > div { max-width: 13rem; overflow-wrap: anywhere; }
td.long > div { width: 22rem; max-width: none; }
td ul { margin: 0; padding-left: 1.1rem; }
td[data-col="score"] { font-weight: 700; }
td[data-col="id"] { color: var(--dim); white-space: nowrap; }
.yes { color: var(--good); font-weight: 700; }
.no { color: var(--dim); }
button { font: inherit; padding: .35rem .9rem; border: 1px solid var(--accent); border-radius: 6px;
  background: transparent; color: var(--accent); cursor: pointer; white-space: nowrap; }
button.copy, button.prepare[aria-pressed="true"] { background: var(--accent); color: var(--on-accent); }
.bar { position: sticky; bottom: 0; z-index: 1; display: flex; flex-wrap: wrap; align-items: center; gap: .75rem;
  padding: .5rem .7rem; background: var(--panel); border: 1px solid var(--line); border-top-width: 2px; }
.bar:not(:has(button)):has(.slider[hidden]) { display: none; }
.slider { flex: 1 1 12rem; height: 1.6rem; margin: 0; accent-color: var(--accent); }
textarea { display: block; width: 100%; max-width: 60rem; margin: .25rem 0 .75rem; padding: .5rem; font: inherit;
  color: inherit; background: var(--panel); border: 1px solid var(--line); border-radius: 6px; }
label { font-weight: 600; }
"""

SCRIPT = """
function requestText(ids, feedback) {
  const parts = [];
  if (ids.length) parts.push("Prepare documents for " + ids.map((id) => "#" + id).join(", ") + ".");
  if (feedback.trim()) parts.push("Feedback: " + feedback.trim());
  return parts.join(" ");
}

if (typeof document !== "undefined") {
  const all = (selector, root = document) => [...root.querySelectorAll(selector)];
  const feedback = document.getElementById("feedback");
  const output = document.getElementById("request");
  const chosen = () => all("button.prepare[aria-pressed=true]").map((button) => button.dataset.id);
  const say = (message) => all(".status").forEach((status) => { status.textContent = message; });
  const refresh = () => {
    output.value = requestText(chosen(), feedback.value);
    all(".chosen").forEach((count) => { count.textContent = chosen().length + " selected"; });
    say("");
  };

  all("button.prepare").forEach((button) => button.addEventListener("click", () => {
    const pressed = button.getAttribute("aria-pressed") !== "true";
    button.setAttribute("aria-pressed", pressed);
    button.textContent = pressed ? "Selected ✓" : "Prepare documents";
    refresh();
  }));
  feedback.addEventListener("input", refresh);

  const copied = () => say("Copied. Paste it into Claude.");
  const copyByHand = () => {
    output.focus();
    output.select();
    if (document.execCommand("copy")) copied();
    else say("Copying failed: copy the text under “Paste this into Claude” yourself.");
  };
  all("button.copy").forEach((button) => button.addEventListener("click", () => {
    refresh();
    if (!output.value) say("Select a job or write feedback first.");
    else if (navigator.clipboard) navigator.clipboard.writeText(output.value).then(copied, copyByHand);
    else copyByHand();
  }));
  refresh();

  // a slider that stays at the bottom of the window while its table is on screen
  all(".box").forEach((box) => {
    const scroller = box.querySelector(".scroll");
    const slider = box.querySelector(".slider");
    const fit = () => {
      const hidden = scroller.scrollWidth - scroller.clientWidth;
      slider.max = hidden;
      slider.value = scroller.scrollLeft;
      slider.hidden = hidden <= 0;
    };
    slider.addEventListener("input", () => { scroller.scrollLeft = slider.value; });
    scroller.addEventListener("scroll", () => { slider.value = scroller.scrollLeft; });
    const observer = new ResizeObserver(fit);
    observer.observe(scroller);
    observer.observe(scroller.firstElementChild);
  });
}
"""


def text(row: dict, key: str) -> str:
    return (row.get(key) or "").strip()


def score(row: dict) -> float:
    try:
        return float(text(row, "fit_score"))
    except ValueError:
        return -1.0  # no score (e.g. a hard filter): last


def is_link(url: str) -> bool:
    return url.lower().startswith(("http://", "https://"))


def content(column: str, row: dict) -> str:
    """The escaped HTML of one cell."""
    url = text(row, "url")
    if column == "prepare":
        return (f'<button type="button" class="prepare" data-id="{html.escape(text(row, "id"))}" '
                'aria-pressed="false">Prepare documents</button>')
    if column == "id":
        return "#" + html.escape(text(row, "id"))
    if column == "role":
        role = html.escape(text(row, "role"))
        if not is_link(url):
            return role
        return f'<a href="{html.escape(url)}" target="_blank" rel="noopener noreferrer">{role}</a>'
    if column == "score":
        return html.escape(text(row, "fit_score"))
    if column == "recommendation":
        if row.get("status") == "shortlisted":
            return '<span class="yes">Apply</span>'
        return '<span class="no">Skip</span>'
    if column == "requirements":
        items = [i.strip() for i in text(row, column).split(";") if i.strip()]
        return "<ul>" + "".join(f"<li>{html.escape(i)}</li>" for i in items) + "</ul>" if items else ""
    if column == "where":  # a board_only url that is a note ("in the ... alert of ...")
        return "" if is_link(url) else html.escape(url)
    return html.escape(text(row, column))


def table(table_id: str, columns, rows: list[dict]) -> str:
    head = "".join(f"<th>{heading}</th>" for _, heading in columns)
    body = "".join(
        "<tr>" + "".join(f'<td data-col="{c}"{" class=long" if c in LONG_COLUMNS else ""}><div>{content(c, r)}</div></td>'
                         for c, _ in columns) + "</tr>\n"
        for r in rows)
    return f'<table id="{table_id}">\n<thead><tr>{head}</tr></thead>\n<tbody>\n{body}</tbody>\n</table>'


def section(title: str, note: str, table_html: str, controls: str = "") -> str:
    return f"""<section class="box">
<h2>{title}</h2>
<p class="dim">{note}</p>
<div class="scroll">
{table_html}
</div>
<div class="bar"><input type="range" class="slider" min="0" step="any" value="0" aria-label="Slide the table sideways">{controls}</div>
</section>
"""


def page(day: str, rows: list[dict]) -> str:
    found = sorted((r for r in rows if text(r, "date_found") == day), key=score, reverse=True)
    read = [r for r in found if r.get("status") in ("shortlisted", "skipped")]
    board = [r for r in found if r.get("status") == "board_only"]
    wanted = sum(r.get("status") == "shortlisted" for r in read)
    body = ""
    if read:
        body += section(
            "Jobs read",
            "Best score first; jobs without a score are last. The recommendation is the tracker status: "
            "Apply = shortlisted, Skip = skipped. The role opens the job ad.",
            table("read", READ_COLUMNS, read),
            '<span class="chosen">0 selected</span><button type="button" class="copy">Copy request</button>'
            '<span class="status dim" role="status"></span>')
    else:
        body += f"<p>No jobs with a read ad were recorded on {day}.</p>\n"
    if board:
        columns = [(c, h) for c, h in BOARD_COLUMNS if any(content(c, r) for r in board)]
        body += section(
            "Only on the job board",
            "Their ads could not be read, so the score is a rough one from the alert email. "
            "Open them yourself and paste an ad’s text into Claude to have it scored in full.",
            table("board", columns, board))
    return f"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Job search results {day}</title>
<style>{STYLE}</style>
</head>
<body>
<h1>Job search results, {day}</h1>
<p>{wanted} to apply · {len(read) - wanted} skipped · {len(board)} only on the job board</p>
{body}<section>
<h2>Your request</h2>
<p class="dim">Choose jobs with their Prepare documents buttons and write any feedback. Copy the request and paste it
into Claude: the page sends nothing by itself.</p>
<label for="feedback">Feedback for Claude</label>
<textarea id="feedback" rows="4"></textarea>
<label for="request">Paste this into Claude</label>
<textarea id="request" readonly rows="3"></textarea>
<button type="button" class="copy">Copy request</button>
<span class="status dim" role="status"></span>
</section>
<script>{SCRIPT}</script>
</body>
</html>
"""


def open_in_browser(path: Path) -> bool:
    """Hand the file to the desktop's default browser; False when nothing could."""
    if sys.platform == "darwin":
        openers = ("open",)
    elif "microsoft" in platform.release().lower():  # WSL: the browser is on the Windows side
        openers = ("wslview", "explorer.exe")
    else:
        openers = ("xdg-open",)
    name = next((n for n in openers if shutil.which(n)), "")
    if not name:
        return False
    target = str(path)
    if name == "explorer.exe":
        target = subprocess.run(["wslpath", "-w", target], capture_output=True, text=True).stdout.strip() or target
    proc = subprocess.Popen([name, target], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                            start_new_session=True)
    try:
        return proc.wait(timeout=10) == 0 or name == "explorer.exe"  # explorer.exe exits 1 on success too
    except subprocess.TimeoutExpired:  # an opener that stays as long as the browser does
        return True


def iso_date(value: str) -> str:
    return date.fromisoformat(value).isoformat()


def main(argv: list[str]) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--date", type=iso_date, default=date.today().isoformat(),
                        help="the search day, as the tracker's date_found (default: today)")
    parser.add_argument("--out", type=Path, help="where to write the page")
    parser.add_argument("--no-open", action="store_true", help="write the page without opening it")
    a = parser.parse_args(argv)
    _, rows = tracker.read()
    out = (a.out or tracker.TRACKER.parent / "reports" / f"results-{a.date}.html").resolve()
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(page(a.date, rows), encoding="utf-8")
    print(out)
    if not a.no_open and not open_in_browser(out):
        print(f"Could not open a browser. Open the file in your browser yourself: {out}", file=sys.stderr)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
