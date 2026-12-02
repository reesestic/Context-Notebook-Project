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
    assert page.evaluate("document.querySelector('[name=why]').validity.valueMissing")  # the form says so before it is sent
    page.evaluate("document.querySelector('[name=why]').required = false")
    page.get_by_role("button", name="Add entry").click()
    sync_api.expect(page.locator(".toast.error")).to_be_visible()
    sync_api.expect(page.get_by_label("What")).to_have_value("A decision with no reason")


def test_a_rejected_import_keeps_what_the_server_sent_back(page):
    page.goto(f"{page.base}/import")
    page.locator("input[type=file]").set_input_files({"name": "x.json", "mimeType": "application/json", "buffer": b'{"oops": 1}'})
    page.get_by_role("button", name="Check it").click()
    sync_api.expect(page.locator(".notice.bad")).to_be_visible()
    sync_api.expect(page.get_by_label("The AI's answer")).to_have_value('{"oops": 1}')


def test_removed_steps_stay_removed_after_an_error(page):
    Workflows(page.nb).save_approved(dict(name="Flow", purpose="p", when_to_use="w", steps=["One", "Two", "Three", "Four"]))
    page.goto(f"{page.base}/w/flow/edit")
    for _ in range(2):
        page.get_by_role("button", name="Remove").last.click()
    page.get_by_text("More", exact=True).click()
    page.get_by_label("Tags").fill("x")
    page.evaluate("document.querySelector('[name=purpose]').value = ' '")
    page.get_by_role("button", name="Save", exact=True).click()
    sync_api.expect(page.locator(".toast.error")).to_be_visible()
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
    page.get_by_role("button", name="Save as a copy").click()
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
    dest = page.locator("[data-dest]")
    assert dest.all_inner_texts() == ["New project", "New project", "Demo Project"] and not page.locator("[name=name_0]").is_visible()
    dest.nth(2).click()
    assert not page.locator("[name=name_2]").is_visible()
    page.locator("[name=target_2]").select_option("")
    assert page.locator("[name=name_2]").is_visible() and dest.nth(2).inner_text() == "New project"
    page.locator("[name=target_2]").select_option("demo-project")
    assert dest.nth(2).inner_text() == "Demo Project"
    page.locator("#pick-all").check()
    page.locator("#pick-all").uncheck()
    assert go.is_disabled()
    page.get_by_label("Import Alpha").check()
    go.click()
    page.get_by_text("1 project, 1 new. Now pick what to add.").wait_for()
    assert {p["id"] for p in page.nb.projects()} == {"alpha", "demo-project"}


def test_the_add_link_opens_the_form_from_anywhere(page):
    page.goto(f"{page.base}/p/demo-project#add")
    assert page.locator("#add").evaluate("e => e.open") and page.get_by_label("What").is_visible()
    page.get_by_role("button", name="Cancel").click()
    assert not page.locator("#add").evaluate("e => e.open")
    page.evaluate("location.hash = 'add'")
    page.wait_for_timeout(100)
    assert page.locator("#add").evaluate("e => e.open")
    why, date = page.locator("[name=why]"), page.locator("#add [name=date]")
    assert why.evaluate("e => e.required") and not date.evaluate("e => e.required")
    page.get_by_label("Kind").select_option("deadline")
    assert date.evaluate("e => e.required") and not why.evaluate("e => e.required") and not why.is_visible()
    page.get_by_label("Kind").select_option("note")
    assert not date.evaluate("e => e.required") and not date.is_visible()


@pytest.mark.parametrize("width", [360, 400, 760])
def test_nothing_is_cut_off_on_a_narrow_screen(page, width):
    page.nb.add_entry("demo-project", "deadline", "Talk", date="2099-12-03")
    page.set_viewport_size({"width": width, "height": 800})
    for path in ("/", "/p/demo-project", "/p/demo-project/timeline", "/import", "/import/all", "/review", "/workflows", "/connect"):
        page.goto(page.base + path)
        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth"), path
        for link in page.locator(".nav a, .tabs a").all():
            box, lines = link.bounding_box(), link.evaluate("e => e.getClientRects().length")
            assert box["x"] >= 0 and box["x"] + box["width"] <= width and lines == 1, (path, link.inner_text())
        tops = {round(link.bounding_box()["y"]) for link in page.locator(".nav a").all()}
        assert len(tops) == 1, (path, "the menu is one row")


def test_the_message_goes_away_and_does_not_cover_the_page(page):
    page.goto(f"{page.base}/p/demo-project#add")
    page.get_by_label("Kind").select_option("status")
    page.get_by_label("What").fill("Under way")
    page.get_by_role("button", name="Add entry").click()
    toast = page.locator("#toast")
    sync_api.expect(toast).to_be_visible()
    assert toast.bounding_box()["height"] < 80
    toast.get_by_label("Close").click()
    sync_api.expect(toast).to_have_class("toast ok gone")


def test_import_and_review_without_reading_any_help(page):
    """Only buttons and boxes: from an empty notebook to an accepted claim."""
    import json

    reply = {"ai": "chatgpt", "projects": [{"name": "Garden", "facts": [
        {"kind": "note", "text": "Tulips go in the front bed", "confidence": "high", "evidence": {"type": "user_said", "detail": "chat"}},
        {"kind": "note", "text": "Maybe add a pond", "confidence": "low", "evidence": {"type": "inferred"}}]}]}
    page.goto(page.base + "/import/all")
    page.get_by_label("The AI's answer").fill(json.dumps(reply))
    page.get_by_role("button", name="Find my projects").click()
    page.get_by_role("button", name="Import 1 project").click()
    needs, fine = page.locator("#needs"), page.locator("#fine")
    sync_api.expect(needs).to_contain_text("Maybe add a pond")
    sync_api.expect(fine).to_contain_text("Tulips go in the front bed")
    needs.get_by_role("button", name="Skip").click()
    page.get_by_role("button", name="Add it").click()
    sync_api.expect(page.get_by_text("Nothing to review")).to_be_visible()
    assert [e["text"] for e in page.nb.entries("garden")] == ["Tulips go in the front bed"]


def test_choosing_another_ai_loses_nothing_and_names_are_copied_as_they_are(page):
    page.nb.create_project("Save $$ plan $& more")
    page.goto(page.base + "/import")
    page.get_by_label("Project").select_option("save-plan-more")
    page.get_by_label("The AI's answer").fill("half a reply")
    prompt = page.locator("#prompt")
    assert "Project: Save $$ plan $& more" in prompt.text_content() and '"ai": "chatgpt"' in prompt.text_content()
    page.get_by_role("link", name="Claude").click()
    assert "Project: Save $$ plan $& more" in prompt.text_content() and '"ai": "claude"' in prompt.text_content()
    assert page.get_by_label("The AI's answer").input_value() == "half a reply"
    page.goto(page.base + "/import?project=save-plan-more")
    page.get_by_label("Project").select_option("demo-project")
    assert "Project: Demo Project" in prompt.text_content() and "Save" not in prompt.text_content()


def test_selecting_text_on_a_card_decides_nothing(page):
    from notebook.imports import Imports

    page.nb.add_entry("demo-project", "deadline", "Talk", date="2099-12-03", key="talk")
    Imports(page.nb).run({"schema_version": "1.0", "ai": "chatgpt", "project": "Demo Project", "facts": [
        {"kind": "deadline", "text": "Talk", "date": "2099-12-04", "key": "talk", "confidence": "high", "evidence": {"type": "user_said", "detail": "x"}}]})
    page.goto(page.base + "/review")
    page.locator(".box .tx").first.click()
    page.locator(".box .d").last.click()
    assert Imports(page.nb).queue() and page.url.endswith("/review")
    page.get_by_role("button", name="Keep Dec 3").press("Enter")
    page.get_by_text("Nothing to review").wait_for()
    assert page.nb.entries("demo-project", kind="deadline")[0]["date"] == "2099-12-03"


@pytest.mark.parametrize("width", range(320, 1301, 70))
def test_no_page_is_wider_than_the_window(page, width):
    from notebook.imports import Imports

    for n in range(12):
        Imports(page.nb).run({"schema_version": "1.0", "ai": "chatgpt", "project": "Demo Project", "facts": [
            {"kind": "note", "text": f"Item {n} of number {n * 7}", "confidence": "low"}]})
    with page.nb.tx() as conn:
        conn.execute("INSERT OR REPLACE INTO meta(key, value) VALUES ('demo_seeded_at', '2026-01-01')")
    page.set_viewport_size({"width": width, "height": 768})
    for path in ("/", "/review", "/import", "/connect", "/workflows"):
        page.goto(page.base + path)
        assert page.evaluate("document.documentElement.scrollWidth - innerWidth") <= 0, path
    page.locator("details.help summary").first.click()
    box = page.locator("details.help .pop").first.bounding_box()
    assert box["x"] >= 0 and box["x"] + box["width"] <= width
