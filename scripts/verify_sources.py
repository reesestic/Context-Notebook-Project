"""Fetch every seed workflow's source and check that each step's support phrase is on the page.

Usage: uv run python scripts/verify_sources.py [--write]
--write records the result in docs/sources.md. Exits 1 if any phrase is missing.
"""
import json
import re
import sys
from datetime import datetime
from pathlib import Path

from bs4 import BeautifulSoup

from notebook import urlfetch

ROOT = Path(__file__).resolve().parents[1]


def norm(text):
    return re.sub(r"[^a-z0-9]+", " ", text.lower()).strip()


lines, bad = [], 0
for path in sorted((ROOT / "seeds" / "workflows").glob("*.json")):
    card = json.loads(path.read_text(encoding="utf-8"))
    final, html = urlfetch.fetch(card["check_url"])
    text = norm(BeautifulSoup(html, "html.parser").get_text(" "))
    lines.append(f"\n## {card['name']}\n\n- Cited as: [{card['citation_title']}]({card['citation_url']})\n- Checked: {final}\n")
    for n, step in enumerate(card["steps"], 1):
        ok = norm(step["support"]) in text
        bad += not ok
        done = "from the source" if step["done_when_from"] == "source" else "written by us"
        lines.append(f"- [{'x' if ok else ' '}] Step {n}: \"{step['support']}\" ('done when' {done})")
        if not ok:
            print("MISSING", card["id"], n, step["support"])
print(f"{bad} missing phrases")
if "--write" in sys.argv:
    head = ("> AI-written internal notes for the team. Not the submission README.\n\n# Sources for the seeded workflows\n\n"
            f"Checked {datetime.now().astimezone():%Y-%m-%d %H:%M %Z} with `uv run python scripts/verify_sources.py --write`. "
            "A ticked box means that phrase was found on the live page. The step wording is ours; the phrase shows where it comes from.\n")
    (ROOT / "docs" / "sources.md").write_text(head + "\n".join(lines) + "\n", encoding="utf-8")
sys.exit(1 if bad else 0)
