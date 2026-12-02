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

    lap, times = time.time(), {}

    def done(step):
        global lap
        times[step], lap = time.time() - lap, time.time()

    def settle():
        page.wait_for_timeout(1000)  # Review's buttons and keys wake 0.8 s after a question appears

    # 1. The problem
    page.goto(url)
    page.screenshot(path=OUT / "1-projects.png")
    page.get_by_role("link", name="CS 598 Final Project").click()
    expect(page.locator(".status-line .who")).to_have_text("Claude")  # the grey word says who wrote it
    page.screenshot(path=OUT / "1-project.png")
    done("1 the problem")

    # 2. Bring in what ChatGPT knows
    page.get_by_role("link", name="Import", exact=True).click()
    page.get_by_role("button", name="I already have its reply").click()
    page.get_by_label("The AI's answer").fill((ROOT / "demo" / "imports" / "chatgpt_export.json").read_text())
    page.get_by_role("button", name="Check it").click()
    expect(page.get_by_role("heading", name="Which date is right?")).to_be_visible()
    expect(page.locator(".ask-card:visible .of")).to_have_text("3 left")
    page.screenshot(path=OUT / "2-import.png", full_page=True)
    settle()
    page.locator(".choice:visible", has_text="Dec 3, 2:00 PM").click()
    expect(page.get_by_text("Kept Dec 3, 2:00 PM.")).to_be_visible()
    expect(page.get_by_role("heading", name="Add this to your notebook?")).to_be_visible()
    expect(page.get_by_text("ChatGPT guessed this.")).to_be_visible()
    settle()
    page.get_by_role("button", name="No, leave it out").click()
    expect(page.get_by_text("Skipped.", exact=True)).to_be_visible()
    expect(page.get_by_role("heading", name="Which wording should stay?")).to_be_visible()
    settle()
    page.locator(".choice:visible", has_text="What your notebook says").click()
    expect(page.get_by_text("That’s everything that needed you.")).to_be_visible()
    expect(page.get_by_text("3 look fine:")).to_be_visible()
    settle()
    page.get_by_role("button", name="Add them").click()
    expect(page.get_by_text("Added 3.")).to_be_visible()
    page.screenshot(path=OUT / "2-import-done.png", full_page=True)
    done("2 bring in what ChatGPT knows")

    # 3. Claude picks it up: what Claude would write, then exactly what the script points at
    page.get_by_role("link", name="Open CS 598 Final Project").click()
    expect(page.locator(".change summary")).to_contain_text("One feature per session · 6 steps")
    nb.record_decision("cs-598-final-project", "Show the AGENTS.md baseline on a slide", "People will ask about it", source="user", via="claude-code")
    page.reload()
    page.locator(".tabs").get_by_role("link", name="Timeline").click()
    top = page.locator(".entry").first
    expect(top).to_contain_text("Show the AGENTS.md baseline on a slide")
    expect(top.locator(".who")).to_have_text("Claude")
    top.locator(".open").click()
    expect(page.get_by_text("your words, through Claude Code")).to_be_visible()
    done("3 Claude picks it up (browser part)")

    # 4. Codex continues
    nb.add_entry("cs-598-final-project", "status", "Baseline slide goes in next", source="codex", via="codex-mcp-client")
    page.get_by_role("link", name="← CS 598 Final Project").click()
    expect(page.locator(".status-line")).to_contain_text("Baseline slide goes in next")
    expect(page.locator(".status-line .who")).to_have_text("Codex")
    page.screenshot(path=OUT / "4-project-after.png", full_page=True)
    done("4 Codex continues (browser part)")

    # 5. The workflow you used
    page.get_by_text("Change", exact=True).click()
    page.get_by_role("button", name="Draft one from this project's history").click()
    expect(page.get_by_text("No AI gets it until you keep it")).to_be_visible()
    expect(page.get_by_text("From your timeline").first).to_be_visible()
    page.screenshot(path=OUT / "5-proposal.png", full_page=True)
    page.get_by_role("link", name="Edit", exact=True).click()
    page.get_by_role("button", name="Add a step").click()
    page.get_by_label("What to do").last.fill("Rehearse it out loud")
    page.get_by_role("button", name="Save and turn on").click()
    expect(page.get_by_text("is on. One feature per session is also on.")).to_be_visible()
    expect(page.locator(".change summary")).to_contain_text("How we worked on CS 598 Final Project")
    expect(page.locator(".change summary")).to_contain_text("One feature per session")
    page.screenshot(path=OUT / "5-tweaked.png", full_page=True)
    page.get_by_role("link", name="What an AI sees").click()
    expect(page.locator("#brief")).to_contain_text("Rehearse it out loud")
    page.screenshot(path=OUT / "5-ai-sees.png", full_page=True)
    done("5 the workflow you used")
    browser.close()
on = [c["name"] for c in Workflows(nb).active_for("cs-598-final-project")]
assert not errors, errors
print(f"rehearsal passed in {time.time() - start:.1f}s; workflows on: {on}; screenshots in demo/fallback")
for step, secs in times.items():
    print(f"  step {step}: {secs:.1f}s of machine clicks (not a human time)")
