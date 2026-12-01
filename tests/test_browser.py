"""Behavior that only exists in a real browser. Skipped when Chrome is not installed."""

import socket
import threading
import time

import pytest
import uvicorn

from notebook.store import Notebook
from notebook.web.app import create_app
from notebook.workflows import Workflows

sync_api = pytest.importorskip("playwright.sync_api")


@pytest.fixture(scope="module")
def chrome():
    try:
        p = sync_api.sync_playwright().start()
    except Exception as exc:
        pytest.skip(f"playwright not available: {exc}")
    try:
        browser = p.chromium.launch(channel="chrome", headless=True)
    except Exception:
        p.stop()
        pytest.skip("Chrome is not installed")
    yield browser
    browser.close()
    p.stop()


@pytest.fixture
def page(chrome, tmp_path):
    nb = Notebook(tmp_path / "data")
    nb.create_project("Demo Project", "x")
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        port = s.getsockname()[1]
    server = uvicorn.Server(uvicorn.Config(create_app(nb, with_mcp=False), host="127.0.0.1", port=port, log_level="warning"))
    thread = threading.Thread(target=server.run, daemon=True)
    thread.start()
    while not server.started:
        time.sleep(0.02)
    ctx = chrome.new_context()
    pg = ctx.new_page()
    pg.base, pg.nb = f"http://127.0.0.1:{port}", nb
    yield pg
    ctx.close()
    server.should_exit = True
    thread.join(5)


def test_double_click_submits_once(page):
    page.goto(f"{page.base}/p/demo-project")
    page.get_by_role("link", name="Add an entry").click()
    page.get_by_label("Kind").select_option("note")
    page.get_by_label("What").fill("Only once")
    page.get_by_role("button", name="Add entry").dblclick()
    page.wait_for_load_state()
    time.sleep(0.4)
    assert len(page.nb.entries("demo-project", kind="note")) == 1


def test_typed_text_comes_back_after_an_error(page):
    page.goto(f"{page.base}/p/demo-project")
    page.get_by_role("link", name="Add an entry").click()
    page.get_by_label("What").fill("A decision with no reason")
    page.get_by_role("button", name="Add entry").click()
    sync_api.expect(page.locator(".flash.error")).to_be_visible()
    sync_api.expect(page.get_by_label("What")).to_have_value("A decision with no reason")


def test_a_rejected_import_keeps_what_the_server_sent_back(page):
    page.goto(f"{page.base}/import")
    page.locator("input[type=file]").set_input_files({"name": "x.json", "mimeType": "application/json", "buffer": b'{"oops": 1}'})
    page.get_by_role("button", name="Check it").click()
    sync_api.expect(page.locator(".flash.error")).to_be_visible()
    sync_api.expect(page.get_by_label("The AI's answer")).to_have_value('{"oops": 1}')


def test_removed_steps_stay_removed_after_an_error(page):
    Workflows(page.nb).save_approved(dict(name="Flow", purpose="p", when_to_use="w", steps=["One", "Two", "Three", "Four"]))
    page.goto(f"{page.base}/w/flow/edit")
    for _ in range(2):
        page.get_by_role("button", name="Remove").last.click()
    page.get_by_label("Tags").fill("x")
    page.evaluate("document.querySelector('[name=purpose]').value = ' '")
    page.get_by_role("button", name="Save new version").click()
    sync_api.expect(page.locator(".flash.error")).to_be_visible()
    assert page.locator(".editstep [name=step_do]").count() == 2


def test_form_works_again_after_a_stopped_submit(page):
    page.goto(f"{page.base}/p/demo-project")
    page.get_by_role("link", name="Add an entry").click()
    page.evaluate("""() => { const f = document.querySelector('form[action$="/entries"]'); f.dataset.sent = ''; f.dispatchEvent(new Event('submit', {bubbles: true, cancelable: true})); }""")
    assert page.evaluate("document.querySelector('form[action$=\"/entries\"]').dataset.sent") == "1"
    page.wait_for_timeout(3200)
    assert page.evaluate("document.querySelector('form[action$=\"/entries\"]').dataset.sent") is None


def test_save_as_separate_workflow_still_works(page):
    Workflows(page.nb).save_approved(dict(name="Flow", purpose="p", when_to_use="w", steps=["One"]))
    page.goto(f"{page.base}/w/flow/edit")
    page.get_by_label("Name").fill("Other flow")
    page.get_by_role("button", name="Save as a separate workflow").click()
    sync_api.expect(page.get_by_role("heading", name="Other flow")).to_be_visible()
    assert Workflows(page.nb).get("other-flow")["parent"] == "flow@1"


def test_picking_projects(page):
    import json

    reply = {"ai": "chatgpt", "projects": [{"name": n, "facts": [{"kind": "note", "text": f"{n} is a thing", "confidence": "high",
                                            "evidence": {"type": "user_said", "detail": "chat"}}]} for n in ("Alpha", "Beta", "Demo Project")]}
    page.goto(page.base + "/import/all")
    page.get_by_label("The AI's answer").fill(json.dumps(reply))
    page.get_by_role("button", name="Find my projects").click()
    go = page.locator("#pick-go")
    assert go.inner_text() == "Import 3 projects"
    page.get_by_label("Import Beta").uncheck()
    assert go.inner_text() == "Import 2 projects" and page.locator("#pick-all").evaluate("e => e.indeterminate")
    assert page.locator("[name=name_0]").is_visible() and not page.locator("[name=name_2]").is_visible()
    page.locator("[name=target_2]").select_option("")
    assert page.locator("[name=name_2]").is_visible()
    page.locator("[name=target_2]").select_option("demo-project")
    page.locator("#pick-all").check()
    page.locator("#pick-all").uncheck()
    assert go.is_disabled()
    page.get_by_label("Import Alpha").check()
    go.click()
    page.get_by_text("1 project imported, 1 new").wait_for()
    assert {p["id"] for p in page.nb.projects()} == {"alpha", "demo-project"}
