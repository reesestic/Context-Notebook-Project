"""Screenshot every main screen, light and dark, from a throwaway copy of the demo data.

Usage: uv run python scripts/screenshots.py [out_dir]   (default docs/screenshots)
"""
import socket
import sys
import tempfile
import threading
import time
from pathlib import Path

import uvicorn
from playwright.sync_api import sync_playwright

from notebook import demo, propose
from notebook.imports import Imports
from notebook.store import Notebook
from notebook.web.app import create_app
from notebook.workflows import Workflows

ROOT = Path(__file__).resolve().parents[1]
out = Path(sys.argv[1]) if len(sys.argv) > 1 else ROOT / "docs" / "screenshots"
out.mkdir(parents=True, exist_ok=True)
tmp = Path(tempfile.mkdtemp())
demo.reset(tmp / "demo")
nb = Notebook(tmp / "demo")
imp, wf = Imports(nb), Workflows(nb)
ids = {n: imp.run((ROOT / "demo" / "imports" / f"{n}_export.json").read_text())["import_id"] for n in ("chatgpt", "gemini")}
draft = propose.save_proposal(nb, "cs-598-final-project", source="user", via="app")
wf.tweak("one-feature-per-session", {
    "name": "One feature per session", "purpose": "Make steady progress across sessions without half-finished work.",
    "when_to_use": "Any build that takes more than one session or more than one AI.",
    "steps": [{"do": "Read the notebook brief and git log.", "done_when": "You can say what was finished last"},
              {"do": "Pick one feature.", "done_when": "One item is named"},
              {"do": "Test it end to end.", "done_when": "It works in the running app"},
              {"do": "Commit, and record it in the notebook.", "done_when": "Both show it"}]})
empty = Notebook(tmp / "empty")

PAGES = {
    "01-projects": "/", "02-project": "/p/cs-598-final-project", "03-timeline": "/p/cs-598-final-project/timeline",
    "04-ai-sees": "/p/cs-598-final-project/brief", "05-import": "/import?project=cs-598-final-project",
    "06-import-result": f"/imports/{ids['chatgpt']}", "07-review": "/review", "08-workflows": "/workflows",
    "09-workflow": "/w/plan-build-evaluate", "10-proposal": f"/w/{draft['workflow_id']}?v={draft['version']}",
    "11-diff": "/w/one-feature-per-session/diff?a=1&b=2", "12-tweak": "/w/one-feature-per-session/edit",
    "13-entry": "/e/" + nb.entries("cs-598-final-project", kind="status")[0]["entry_id"],
    "14-search": "/search?q=notebook", "15-connect": "/connect",
}


def serve(app):
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        port = s.getsockname()[1]
    server = uvicorn.Server(uvicorn.Config(app, host="127.0.0.1", port=port, log_level="warning"))
    threading.Thread(target=server.run, daemon=True).start()
    while not server.started:
        time.sleep(0.02)
    return f"http://127.0.0.1:{port}"


main, blank = serve(create_app(nb, with_mcp=False)), serve(create_app(empty, with_mcp=False))
problems = []
with sync_playwright() as p:
    browser = p.chromium.launch(channel="chrome", headless=True)
    for theme in ("light", "dark"):
        ctx = browser.new_context(viewport={"width": 1280, "height": 800}, color_scheme=theme)
        page = ctx.new_page()
        page.on("console", lambda m: problems.append(m.text) if m.type == "error" else None)
        page.on("pageerror", lambda e: problems.append(str(e)))
        for name, path in PAGES.items():
            page.goto(main + path)
            page.wait_for_timeout(900)  # past the 0.8 s hold on deciding buttons
            wide = page.evaluate("document.documentElement.scrollWidth - innerWidth")
            if wide > 0:
                problems.append(f"{name} {theme}: {wide}px too wide")
            page.screenshot(path=out / f"{name}-{theme}.png", full_page=True)
        for name, path in (("16-empty-projects", "/"), ("17-empty-review", "/review")):
            page.goto(blank + path)
            page.wait_for_timeout(900)  # past the 0.8 s hold on deciding buttons
            page.screenshot(path=out / f"{name}-{theme}.png")
        ctx.close()
    for label, width in (("phone", 390), ("half", 760), ("960", 960)):  # half: side by side with a terminal
        ctx = browser.new_context(viewport={"width": width, "height": 800})
        page = ctx.new_page()
        for name, path in PAGES.items():
            page.goto(main + path)
            page.wait_for_timeout(900)  # past the 0.8 s hold on deciding buttons
            wide = page.evaluate("document.documentElement.scrollWidth - innerWidth")
            if wide > 0:
                problems.append(f"{name} {label}: {wide}px too wide")
            if name in ("01-projects", "02-project", "06-import-result", "10-proposal", "12-tweak") and label != "960":
                page.screenshot(path=out / f"{name}-{label}.png", full_page=True)
    for f in imp.queue():  # the end of Review: what looks fine, and the page's one filled button
        if not f["fine"]:
            imp.resolve(f["id"], "keep_notebook" if f["rival"] or f["same_slot"] or f["classification"] == "conflict" else "reject", shown=f["shown"]) \
                if not f["rival"] else imp.pick(f["id"], "this", shown=f["shown"])
    for theme in ("light", "dark"):
        ctx = browser.new_context(viewport={"width": 1280, "height": 800}, color_scheme=theme)
        page = ctx.new_page()
        page.goto(main + "/review")
        page.wait_for_timeout(900)  # past the 0.8 s hold on deciding buttons
        page.screenshot(path=out / f"07-review-end-{theme}.png", full_page=True)
        ctx.close()
    browser.close()
print(f"{len(list(out.glob('*.png')))} screenshots in {out}")
print("problems:", problems or "none")
