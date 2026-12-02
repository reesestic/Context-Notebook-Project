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
    page.get_by_role("button", name="I already have its reply").click()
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
    page.get_by_role("button", name="I already have its reply").click()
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
    page.get_by_role("button", name="I already have its reply").click()
    page.get_by_label("The AI's answer").fill(json.dumps(reply))
    page.get_by_role("button", name="Find my projects").click()
    page.get_by_role("button", name="Import 1 project").click()
    sync_api.expect(page.get_by_role("heading", name="Add this to your notebook?")).to_be_visible()
    sync_api.expect(page.locator(".ask-card:visible .claim")).to_have_text("Maybe add a pond")
    sync_api.expect(page.locator("#fine")).to_be_hidden()  # one thing at a time: what looks fine comes after the question
    page.wait_for_timeout(SETTLE)
    page.get_by_role("button", name="No, leave it out").click()
    sync_api.expect(page.get_by_text("1 looks fine: a note.")).to_be_visible()
    page.get_by_text("See it first").click()
    page.wait_for_timeout(SETTLE)
    sync_api.expect(page.locator("#fine")).to_contain_text("Tulips go in the front bed")
    page.get_by_role("button", name="Add it").click()
    sync_api.expect(page.get_by_text("Nothing to review")).to_be_visible()
    assert [e["text"] for e in page.nb.entries("garden")] == ["Tulips go in the front bed"]


def test_choosing_another_ai_loses_nothing_and_names_are_copied_as_they_are(page):
    page.nb.create_project("Save $$ plan $& more")
    page.goto(page.base + "/import")
    page.get_by_label("Project").select_option("save-plan-more")
    page.get_by_role("button", name="I already have its reply").click()
    page.get_by_label("The AI's answer").fill("half a reply")
    page.get_by_role("button", name="Back to step 1").click()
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
    for words in (".from", ".ask", ".subject"):
        page.locator(words).first.click()
    page.get_by_text("Why is this here?").click()
    assert Imports(page.nb).queue() and page.url.endswith("/review")
    page.wait_for_timeout(SETTLE)
    page.keyboard.press("1")  # the first choice: what the notebook says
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


# ---- the quiet UI (data/ui-redesign-brief.md): one thing matters per screen ----

SETTLE = 1000  # Review's buttons and keys wake 0.8 s after a question appears; a person reading takes longer

QUIET = """() => {
  const probe = document.createElement("i");
  probe.style.background = "var(--accent)";
  document.body.append(probe);
  const accent = getComputedStyle(probe).backgroundColor;
  probe.remove();
  const seen = (el) => {
    const r = el.getBoundingClientRect();
    return r.width > 0 && r.height > 0 && el.checkVisibility({ opacityProperty: true, visibilityProperty: true }) && !el.closest(".toast");
  };
  const rgb = (c) => (c.match(/[\\d.]+/g) || []).map(Number);
  const neutral = (c) => { const [r, g, b, a = 1] = rgb(c); return a === 0 || Math.max(r, g, b) - Math.min(r, g, b) <= 40; };
  const AUTHORS = ["#a34a24", "#4c55c4", "#13806a", "#2a72c8", "#e08a62", "#98a0ff", "#52c2a5", "#72b0f5"].map((h) => {
    const n = parseInt(h.slice(1), 16); return `rgb(${n >> 16}, ${(n >> 8) & 255}, ${n & 255})`; });
  const out = { filled: [], authors: [], loud: [], accent: [] };
  for (const el of document.querySelectorAll("body *")) {
    if (!seen(el)) continue;
    const s = getComputedStyle(el), name = el.tagName + "." + el.className + " " + (el.textContent || "").trim().slice(0, 30);
    const colors = [s.color, s.backgroundColor, ...["Top", "Left"].filter((k) => parseFloat(s[`border${k}Width`]) > 0).map((k) => s[`border${k}Color`])];
    if (el.matches("button, a, input[type=submit]") && s.backgroundColor === accent) out.filled.push(name);
    if (colors.some((c) => AUTHORS.includes(c))) out.authors.push(name);
    if (colors.some((c) => !neutral(c) && c !== accent)) out.loud.push(name + " " + colors.join(" "));
    if (colors.includes(accent) && !el.matches(".dot") && !(el.parentElement && el.parentElement.closest("button, a"))) out.accent.push(name);
  }
  return out;
}"""


@pytest.fixture
def demo_page(chrome, tmp_path):
    from notebook import demo
    from notebook.imports import Imports

    demo.reset(tmp_path / "d")
    nb = Notebook(tmp_path / "d")
    iid = Imports(nb).run((demo.ROOT / "demo" / "imports" / "chatgpt_export.json").read_text(), project="cs-598-final-project")["import_id"]
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        port = s.getsockname()[1]
    server = uvicorn.Server(uvicorn.Config(create_app(nb, with_mcp=False), host="127.0.0.1", port=port, log_level="warning"))
    thread = threading.Thread(target=server.run, daemon=True)
    thread.start()
    while not server.started:
        time.sleep(0.02)
    ctx = chrome.new_context(viewport={"width": 1280, "height": 860})
    pg = ctx.new_page()
    pg.base, pg.nb, pg.iid, pg.ctx = f"http://127.0.0.1:{port}", nb, iid, ctx
    yield pg
    ctx.close()
    server.should_exit = True
    thread.join(5)


@pytest.mark.parametrize("scheme", ["light", "dark"])
def test_one_thing_matters_per_screen(demo_page, scheme):
    from notebook import propose

    page, nb = demo_page, demo_page.nb
    draft = propose.save_proposal(nb, "cs-598-final-project", source="claude", via="claude-code")
    wid = next(c["workflow_id"] for c in Workflows(nb).all() if c["state"] == "active")
    entry = nb.entries("cs-598-final-project", kind="decision")[0]["entry_id"]
    nb.create_project("Empty one")
    page.emulate_media(color_scheme=scheme)
    pages = {"/p/cs-598-final-project": 0, "/p/cs-598-final-project/timeline": 0, "/": 1, "/p/cs-598-final-project/brief": 1,
             "/p/cs-598-final-project/imports": 1, "/review": 1, f"/imports/{page.iid}": 1, "/import": 1, "/import/all": 1,
             "/workflows": 1, f"/w/{wid}": 1, f"/w/{draft['workflow_id']}?v={draft['version']}": 1, "/connect": 1, "/p/empty-one": 0,
             f"/e/{entry}": 1, "/search?q=demo": 1}
    for path, most in pages.items():
        page.goto(page.base + path)
        found = page.evaluate(QUIET)
        assert len(found["filled"]) <= most, (path, found["filled"])
        assert found["authors"] == [], (path, found["authors"])  # who wrote it is a quiet word, never a colour
        assert found["loud"] == [], (path, found["loud"])  # the only colour at rest is the accent
        assert len(found["accent"]) <= 1, (path, found["accent"])  # one action or one link, plus small dots
    from notebook.imports import Imports

    imp = Imports(nb)
    for f in imp.facts(page.iid):
        if f["open"] and not f["fine"]:
            imp.resolve(f["id"], "reject", shown=f["shown"]) if not (f["rival"] or f["same_slot"] or f["classification"] == "conflict") else imp.resolve(f["id"], "keep_notebook", shown=f["shown"])
    page.goto(page.base + "/review")  # the end: what looks fine, with the page's one filled button
    found = page.evaluate(QUIET)
    assert [x.split(" ", 1)[1] for x in found["filled"]] == ["Add them"] and found["loud"] == [] and found["authors"] == []


def test_review_asks_one_question_at_a_time(demo_page):
    page, nb = demo_page, demo_page.nb
    page.goto(page.base + "/review")
    cards = page.locator(".ask-card")
    assert cards.count() == 3 and page.locator(".ask-card:visible").count() == 1
    sync_api.expect(page.locator(".ask-card:visible .of")).to_have_text("3 left")
    page.wait_for_timeout(SETTLE)
    page.keyboard.press("l")  # later: nothing was decided, so still 3 left
    sync_api.expect(page.get_by_role("heading", name="Add this to your notebook?")).to_be_visible()
    sync_api.expect(page.locator(".ask-card:visible .of")).to_have_text("3 left")
    for _ in range(2):
        page.wait_for_timeout(SETTLE)
        page.get_by_role("button", name="Decide later").locator("visible=true").click()
    sync_api.expect(page.get_by_text("That’s all for now.")).to_be_visible()
    sync_api.expect(page.get_by_text("3 left for later.")).to_be_visible()
    assert page.locator(".ask-card:visible").count() == 0
    page.get_by_role("button", name="Go back to them").click()
    sync_api.expect(page.get_by_role("heading", name="Which date is right?")).to_be_visible()
    before = {e["entry_id"]: (e["text"], e["date"]) for e in nb.entries("cs-598-final-project")}
    page.wait_for_timeout(SETTLE)
    page.keyboard.press("1")  # keep what the notebook says
    sync_api.expect(page.locator(".ask-card:visible .of")).to_have_text("2 left")
    page.wait_for_timeout(SETTLE)
    page.keyboard.press("1")  # leave ChatGPT's guess out
    sync_api.expect(page.get_by_role("heading", name="Which wording should stay?")).to_be_visible()
    page.wait_for_timeout(SETTLE)
    page.keyboard.press("1")
    sync_api.expect(page.get_by_text("That’s everything that needed you.")).to_be_visible()
    assert {e["entry_id"]: (e["text"], e["date"]) for e in nb.entries("cs-598-final-project")} == before
    page.wait_for_timeout(SETTLE)
    page.get_by_role("button", name="Add them").click()
    page.get_by_text("Nothing to review").wait_for()
    assert len(nb.entries("cs-598-final-project")) == len(before) + 3


def test_keys_menus_and_steps(page):
    page.nb.add_entry("demo-project", "deadline", "Talk", date="2099-12-03")
    page.goto(f"{page.base}/p/demo-project")
    page.keyboard.press("n")
    assert page.locator("#add").evaluate("e => e.open")
    page.goto(f"{page.base}/p/demo-project/timeline")
    assert not page.get_by_role("button", name="Show").is_visible()  # the menu needs no button
    page.get_by_label("Show").select_option("deadline")
    page.wait_for_url("**/timeline?kind=deadline")
    page.context.grant_permissions(["clipboard-read", "clipboard-write"])
    page.goto(f"{page.base}/import")
    paste = page.get_by_label("The AI's answer")
    assert not paste.is_visible()
    page.get_by_label("Project").select_option("demo-project")
    page.get_by_role("button", name="Copy the prompt").click()
    sync_api.expect(paste).to_be_visible()  # once the prompt is copied, the next step is pasting its reply
    sync_api.expect(page.get_by_text("Step 2 of 2 · Prompt copied")).to_be_visible()
    assert not page.get_by_role("button", name="Copy the prompt").is_visible()


def test_nothing_is_decided_before_it_is_seen(demo_page):
    """A double press, a held key or a second click on the same spot must not decide the next question."""
    from notebook.imports import Imports

    page, nb = demo_page, demo_page.nb
    imp = Imports(nb)
    decided = lambda: [f["action"]["action"] for f in imp.facts(page.iid) if f["action"]]  # noqa: E731
    page.goto(page.base + "/review")
    page.wait_for_timeout(SETTLE)
    page.keyboard.press("2")
    page.wait_for_timeout(180)
    page.keyboard.press("2")  # a double press: the second lands on the next question as it appears
    page.wait_for_timeout(SETTLE * 2)
    assert decided() == ["use_date"]
    page.keyboard.down("2")  # a held key repeats, and repeats decide nothing
    page.wait_for_timeout(400)
    page.keyboard.up("2")
    page.wait_for_timeout(SETTLE)
    assert decided() in (["use_date"], ["use_date", "accept"])  # at most the one press that was meant
    before = decided()
    page.goto(page.base + "/review")
    page.wait_for_timeout(SETTLE)
    later = page.get_by_role("button", name="Decide later").locator("visible=true")
    box = later.bounding_box()
    x, y = box["x"] + box["width"] / 2, box["y"] + box["height"] / 2
    page.mouse.click(x, y)
    page.wait_for_timeout(SETTLE * 2)
    page.mouse.click(x, y)  # the same spot, without moving: whatever is under it now is not chosen
    page.wait_for_timeout(SETTLE)
    assert decided() == before


def test_a_stray_enter_adds_nothing(demo_page):
    from notebook.imports import Imports

    page, nb = demo_page, demo_page.nb
    imp = Imports(nb)
    page.goto(page.base + "/review")
    page.wait_for_timeout(SETTLE)
    page.keyboard.press("Enter")  # on a question
    for key in ("1", "1", "1"):  # then answer all three; the end title takes focus
        page.wait_for_timeout(SETTLE)
        page.keyboard.press(key)
    sync_api.expect(page.get_by_text("That’s everything that needed you.")).to_be_visible()
    for _ in range(3):
        page.wait_for_timeout(SETTLE)
        page.keyboard.press("Enter")
    page.wait_for_timeout(SETTLE)
    assert not any(f["action"] and f["action"]["action"] == "accept" for f in imp.facts(page.iid))


def twice(page, target, gap=400):
    """Two clicks on one spot, the second after the page has reloaded under the pointer."""
    box = target.bounding_box()
    x, y = box["x"] + box["width"] / 2, box["y"] + box["height"] / 2
    page.mouse.click(x, y)
    page.wait_for_timeout(gap)
    page.mouse.click(x, y)


def test_a_double_click_in_a_list_or_menu_acts_once(demo_page):
    from notebook.imports import Imports

    page, nb = demo_page, demo_page.nb
    imp = Imports(nb)
    for f in imp.facts(page.iid):
        if f["open"] and not f["fine"]:
            imp.resolve(f["id"], "keep_notebook" if f["classification"] == "conflict" else "reject", shown=f["shown"])
    skipped = lambda: sum(1 for f in imp.facts(page.iid) if f["action"] and f["action"]["action"] == "reject")  # noqa: E731
    before = skipped()
    page.goto(page.base + "/review")
    page.get_by_text("See them first").click()
    page.wait_for_timeout(SETTLE)
    twice(page, page.locator(".fineline").first.get_by_role("button", name="Skip"))  # the next row slides up under the pointer
    page.wait_for_timeout(SETTLE * 2)
    assert skipped() == before + 1
    sync_api.expect(page.locator("#see")).to_have_attribute("open", "")
    page.goto(page.base + "/p/cs-598-final-project")
    page.get_by_text("Change", exact=True).click()
    page.wait_for_timeout(SETTLE)
    on = lambda: [c["workflow_id"] for c in Workflows(nb).active_for("cs-598-final-project")]  # noqa: E731
    before = on()
    twice(page, page.get_by_role("switch", name="Turn on Context habits for long work"))
    page.wait_for_timeout(SETTLE * 2)
    assert sorted(on()) == sorted(before + ["context-habits"])  # turned on once, not on and off again
    sync_api.expect(page.locator("#change")).to_have_attribute("open", "")


def test_a_link_to_the_drafts_shows_the_drafts(demo_page):
    from notebook import propose

    propose.save_proposal(demo_page.nb, "cs-598-final-project", source="claude", via="claude-code")
    demo_page.goto(demo_page.base + "/review#drafts")
    sync_api.expect(demo_page.locator("#drafts")).to_be_visible()
    sync_api.expect(demo_page.get_by_role("link", name="Read it")).to_be_visible()


# what the third round of reviewers found


def test_a_switch_takes_focus_back_only_if_nothing_else_has_it(demo_page):
    page, nb = demo_page, demo_page.nb
    on = lambda: sorted(c["workflow_id"] for c in Workflows(nb).active_for("cs-598-final-project"))  # noqa: E731
    page.goto(page.base + "/p/cs-598-final-project")
    page.get_by_text("Change", exact=True).click()
    page.wait_for_timeout(SETTLE)
    with page.expect_navigation():
        page.get_by_role("switch", name="Turn on Context habits for long work").click()
    after = on()
    assert "context-habits" in after
    page.wait_for_timeout(SETTLE + 300)  # with the mouse, focus is not put back: Space scrolls
    page.keyboard.press("Space")
    page.wait_for_timeout(SETTLE)
    assert on() == after and page.evaluate("document.activeElement === document.body")
    with page.expect_navigation():
        page.get_by_role("switch", name="Turn off Context habits for long work").click()
    with page.expect_navigation():
        page.get_by_role("switch", name="Turn on Context habits for long work").click(delay=0)
    after = on()
    search = page.get_by_label("Search the notebook")
    search.click()  # the reader moves on before the switch wakes
    page.keyboard.type("demo")
    page.wait_for_timeout(SETTLE + 300)
    assert page.evaluate("document.activeElement.name") == "q"
    with page.expect_navigation():
        page.keyboard.press("Enter")  # a search, not a switch
    assert "/search?q=demo" in page.url and on() == after
    page.goto(page.base + "/p/cs-598-final-project")  # with the keyboard, focus stays on the switch it used
    page.get_by_text("Change", exact=True).click()
    page.wait_for_timeout(SETTLE)
    page.get_by_role("switch", name="Turn off Context habits for long work").focus()
    with page.expect_navigation():
        page.keyboard.press("Space")
    page.wait_for_timeout(SETTLE + 300)
    assert page.evaluate("document.activeElement.getAttribute('aria-label')") == "Turn on Context habits for long work"


def test_decide_later_twice_shows_the_next_question(demo_page):
    page = demo_page
    page.goto(page.base + "/review")
    page.wait_for_timeout(SETTLE)
    twice(page, page.get_by_role("button", name="Decide later").locator("visible=true"), gap=150)
    sync_api.expect(page.get_by_role("heading", name="Add this to your notebook?")).to_be_visible()
    assert page.locator(".ask-card:visible .choice").first.evaluate("b => getComputedStyle(b).opacity") == "0.5"  # faded at once, no flash


def test_buttons_are_held_before_the_page_script_runs(demo_page):
    from notebook.imports import Imports

    page, nb = demo_page, demo_page.nb
    imp = Imports(nb)
    page.route("**/static/app.js", lambda route: route.abort())  # the worst case: the script is slow or never comes
    page.goto(page.base + "/review", wait_until="domcontentloaded")
    choice = page.locator(".choice").first
    box = choice.bounding_box()
    page.mouse.click(box["x"] + box["width"] / 2, box["y"] + box["height"] / 2)
    page.wait_for_timeout(SETTLE)
    assert not any(f["action"] for f in imp.facts(page.iid))
    assert choice.evaluate("b => getComputedStyle(b).pointerEvents") == "auto"  # and the hold ends without the script
    with page.expect_navigation():
        choice.click()
    assert any(f["action"] for f in imp.facts(page.iid))


def test_keys_work_after_coming_back(demo_page):
    from notebook.imports import Imports

    page = demo_page
    page.goto(page.base + "/review")
    page.wait_for_timeout(SETTLE)
    search = page.get_by_label("Search the notebook")
    search.click()
    page.keyboard.type("dead")
    page.evaluate("dispatchEvent(new PageTransitionEvent('pageshow', {persisted: true}))")  # Back to a search box: it keeps the typing
    page.wait_for_timeout(SETTLE)
    page.keyboard.type("line 2 l")
    assert search.input_value() == "deadline 2 l" and not any(f["action"] for f in Imports(page.nb).facts(page.iid))
    page.get_by_role("link", name="Workflows").focus()
    page.evaluate("dispatchEvent(new PageTransitionEvent('pageshow', {persisted: true}))")  # Back restores the page as it was left
    page.wait_for_timeout(SETTLE)
    page.keyboard.press("l")
    sync_api.expect(page.get_by_role("heading", name="Add this to your notebook?")).to_be_visible()


def test_focus_moves_only_for_the_keyboard(demo_page):
    """After a reload, focus goes back only for a reader on the keyboard, and never to some other item's button."""
    from notebook.imports import Imports

    page, nb = demo_page, demo_page.nb
    imp = Imports(nb)
    fine = lambda: sum(1 for f in imp.facts(page.iid) if f["fine"] and f["open"])  # noqa: E731
    page.goto(page.base + "/review")
    for _ in range(3):
        page.wait_for_timeout(SETTLE)
        page.keyboard.press("l")
    page.get_by_text("See them first").click()
    page.wait_for_timeout(SETTLE)
    page.locator(".fineline").first.get_by_role("button", name="Skip").focus()
    with page.expect_navigation():
        page.keyboard.press("Enter")
    page.wait_for_timeout(SETTLE + 300)
    assert page.evaluate("!!document.activeElement.closest('.fineline')")  # the next item, not the top of the page
    before = fine()
    with page.expect_navigation():
        page.locator(".fineline").last.get_by_role("button", name="Skip").click()  # the last one, with the mouse
    page.wait_for_timeout(SETTLE + 300)
    page.keyboard.press("Space")  # meant to scroll
    page.wait_for_timeout(SETTLE)
    assert fine() == before - 1 and page.evaluate("document.activeElement === document.body")
    done = lambda: len(nb.entries("cs-598-final-project", include_done=True)) - len(nb.entries("cs-598-final-project"))  # noqa: E731
    page.goto(page.base + "/p/cs-598-final-project")
    page.wait_for_timeout(SETTLE)
    with page.expect_navigation():
        page.locator(".tick").first.click()  # Mark done with the mouse
    after = done()
    page.wait_for_timeout(SETTLE + 300)
    page.keyboard.press("Space")
    page.wait_for_timeout(SETTLE)
    assert done() == after and page.evaluate("document.activeElement === document.body")  # the next entry is not marked too


def test_a_late_page_script_holds_the_page_while_it_changes_it(demo_page):
    """If app.js comes late, it still holds the buttons as it switches Review to one question, so a click aimed before the switch decides nothing."""
    page = demo_page
    held = []
    page.route("**/static/app.js", lambda route: held.append(route))
    page.goto(page.base + "/review", wait_until="commit")
    page.wait_for_timeout(2000)  # awake without its script: every question shows
    assert held and page.locator(".ask-card:visible").count() == 3
    held[0].continue_()
    page.wait_for_function("document.body.classList.contains('focus')")
    assert page.locator(".ask-card:visible .choice").first.evaluate("b => b.disabled")  # what is now under the pointer is held
    page.wait_for_timeout(SETTLE)
    assert page.locator(".ask-card:visible .choice").first.evaluate("b => !b.disabled")


def test_the_page_never_takes_focus_the_reader_put_somewhere(demo_page):
    from notebook.imports import Imports

    page = demo_page
    imp = Imports(page.nb)
    held, hold = [], [False]
    page.route("**/static/app.js", lambda route: held.append(route) if hold[0] else route.continue_())
    page.goto(page.base + "/review")
    page.wait_for_timeout(SETTLE)
    hold[0] = True  # the next page's script comes late
    with page.expect_navigation(wait_until="commit"):
        page.get_by_role("button", name="Dec 3, 2:00 PM").click()
    search = page.get_by_label("Search the notebook")
    search.click()
    page.keyboard.type("plan")
    page.wait_for_timeout(300)
    held[0].continue_()
    page.wait_for_function("document.body.classList.contains('focus')")
    page.keyboard.type(" for 2 l")
    assert search.input_value() == "plan for 2 l" and len([f for f in imp.facts(page.iid) if f["action"]]) == 1
    page.unroute("**/static/app.js")
    on = lambda: sorted(c["workflow_id"] for c in Workflows(page.nb).active_for("cs-598-final-project"))  # noqa: E731
    page.goto(page.base + "/p/cs-598-final-project")  # a keyboard switch, then the reader scrolls before it wakes
    page.get_by_text("Change", exact=True).click()
    page.wait_for_timeout(SETTLE)
    page.get_by_role("switch", name="Turn on Context habits for long work").focus()
    with page.expect_navigation():
        page.keyboard.press("Space")
    after = on()
    page.keyboard.press("PageDown")
    page.wait_for_timeout(SETTLE + 300)
    page.keyboard.press("Space")  # still scrolling: focus was not put back on the switch
    page.wait_for_timeout(SETTLE)
    assert on() == after and "context-habits" in after


def test_the_date_question_does_not_contradict_itself(demo_page):
    page = demo_page
    page.goto(page.base + "/review")
    page.get_by_text("Why is this here?").locator("visible=true").click()
    fold = page.locator(".ask-card:visible .why-here").inner_text()
    assert "does not have" not in fold and "says it is sure" in fold
    page.goto(f"{page.base}/imports/{page.iid}")
    assert page.locator(".bar").inner_text().endswith("ChatGPT’s import")  # one count on screen: the card's "3 left"
