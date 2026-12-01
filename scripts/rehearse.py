"""Click through the browser half of docs/demo-script.md in real Chrome and save the fallback screenshots.

Usage: uv run python scripts/rehearse.py     exits 1 if any step does not do what the script says
"""
import socket
import tempfile
import threading
import time
from pathlib import Path

import uvicorn
from playwright.sync_api import expect, sync_playwright

from notebook import demo
from notebook.store import Notebook
from notebook.web.app import create_app
from notebook.workflows import Workflows

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "demo" / "fallback"
OUT.mkdir(exist_ok=True)
data = Path(tempfile.mkdtemp()) / "data"
demo.reset(data)
nb = Notebook(data)
with socket.socket() as s:
    s.bind(("127.0.0.1", 0))
    port = s.getsockname()[1]
server = uvicorn.Server(uvicorn.Config(create_app(nb, with_mcp=False), host="127.0.0.1", port=port, log_level="warning"))
threading.Thread(target=server.run, daemon=True).start()
while not server.started:
    time.sleep(0.02)
url = f"http://127.0.0.1:{port}"
start = time.time()
with sync_playwright() as p:
    browser = p.chromium.launch(channel="chrome", headless=True)
    page = browser.new_page(viewport={"width": 1280, "height": 900})
    errors = []
    page.on("pageerror", lambda e: errors.append(str(e)))
    page.on("console", lambda m: errors.append(m.text) if m.type == "error" else None)

    page.goto(url)
    page.screenshot(path=OUT / "1-projects.png")
    page.get_by_role("link", name="CS 598 Final Project").click()
    page.screenshot(path=OUT / "1-project.png")

    page.get_by_role("link", name="Import", exact=True).click()
    page.get_by_label("The AI's answer").fill((ROOT / "demo" / "imports" / "chatgpt_export.json").read_text())
    page.get_by_role("button", name="Check it").click()
    expect(page.get_by_text("6 claims checked")).to_be_visible()
    page.screenshot(path=OUT / "2-import.png", full_page=True)
    page.get_by_role("button", name="Keep Dec 3").click()
    expect(page.get_by_text("Kept what the notebook had")).to_be_visible()
    page.locator(".fact", has_text="user study").get_by_role("button", name="Reject").click()
    expect(page.get_by_text("Rejected.")).to_be_visible()
    page.get_by_role("button", name="Add these 3").click()
    expect(page.get_by_text("3 facts added to the notebook")).to_be_visible()
    page.screenshot(path=OUT / "2-import-done.png", full_page=True)

    page.goto(f"{url}/p/cs-598-final-project")
    page.get_by_role("button", name="Find the workflow you used").click()
    expect(page.get_by_text("This is the workflow your timeline shows")).to_be_visible()
    page.screenshot(path=OUT / "5-proposal.png", full_page=True)
    page.get_by_role("link", name="Tweak it").click()
    page.get_by_label("Name").fill("How we ship a class project")
    page.get_by_role("button", name="Add a step").click()
    page.get_by_label("What to do").last.fill("Rehearse it out loud")
    page.get_by_label("Done when").last.fill("Two timed runs under the limit")
    page.get_by_role("button", name="Save and switch on").click()
    expect(page.get_by_role("heading", name="How we ship a class project")).to_be_visible()
    page.screenshot(path=OUT / "5-tweaked.png", full_page=True)
    page.goto(f"{url}/p/cs-598-final-project")
    expect(page.locator(".wf", has_text="How we ship a class project")).to_be_visible()
    page.goto(f"{url}/p/cs-598-final-project/brief")
    expect(page.locator("#brief")).to_contain_text("Rehearse it out loud")
    page.screenshot(path=OUT / "5-ai-sees.png", full_page=True)
    browser.close()
on = [c["name"] for c in Workflows(nb).active_for("cs-598-final-project")]
assert not errors, errors
print(f"rehearsal passed in {time.time() - start:.1f}s; workflows on: {on}; screenshots in demo/fallback")
