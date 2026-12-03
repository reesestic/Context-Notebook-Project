"""The bugs in data/cowork-test-report.md (Dec 1), one by one."""
import json

import pytest

from notebook import context, demo, propose, urlfetch
from notebook.imports import Imports
from notebook.store import Notebook, NotebookError
from notebook.workflows import Workflows

from test_mcp_stdio import call, connect


@pytest.fixture
def seeded(tmp_path):
    demo.reset(tmp_path / "d")
    return Notebook(tmp_path / "d")


# 3


async def test_an_ai_cannot_switch_off_a_workflow(nb, project):
    wf = Workflows(nb)
    wf.save_approved({"name": "Small steps", "purpose": "p", "when_to_use": "w", "steps": ["One"]})
    wf.activate(project, "small-steps", True, source="user", via="app")
    async with connect(nb) as c:
        on = await call(c, "activate_workflow", project=project, id="small-steps")  # already on: no way to 'own' it
        off = await call(c, "activate_workflow", project=project, id="small-steps", on=False)
    assert "on" in on and "only the user can switch a workflow off" in str(off)
    assert [w["workflow_id"] for w in wf.active_for(project)] == ["small-steps"]
    wf.activate(project, "small-steps", False, source="user", via="app")
    assert wf.active_for(project) == []


async def test_an_ai_cannot_switch_back_on_what_the_user_switched_off(nb, project):
    wf = Workflows(nb)
    wf.save_approved({"name": "Small steps", "purpose": "p", "when_to_use": "w", "steps": ["One"]})
    async with connect(nb) as c:
        assert "on" in await call(c, "activate_workflow", project=project, id="small-steps")
        wf.activate(project, "small-steps", False, source="user", via="app")
        again = await call(c, "activate_workflow", project=project, id="small-steps")
    assert "the user switched this workflow off" in str(again) and wf.active_for(project) == []
    wf.activate(project, "small-steps", True, source="user", via="app")
    assert len(wf.active_for(project)) == 1


# 6


def test_a_second_workflow_does_not_push_out_the_history(seeded):
    pid = "cs-598-final-project"
    before = context.build(seeded, pid)
    p = propose.save_proposal(seeded, pid, source="user", via="app")
    wf = Workflows(seeded)
    wf.approve(p["workflow_id"], p["version"])
    after = context.build(seeded, pid)
    assert len(after["active_workflows"]) == 2 and after["estimated_tokens"] <= context.TOKEN_BUDGET
    assert after["omitted"].get("Recent events", 0) == before["omitted"].get("Recent events", 0)
    assert not {"Links", "Deadlines", "Recent decisions", "Open questions"} & set(after["omitted"])
    for card in wf.active_for(pid):
        for step in card["steps"]:
            assert step["do"][:60] in after["text"]


def test_one_workflow_keeps_its_checks(seeded):
    assert "Done when:" in context.build(seeded, "cs-598-final-project")["text"]


# 9


@pytest.mark.parametrize("query, dates", [
    ("deadline", {"2026-12-03T14:00", "2026-12-13T23:59", "2027-01-18"}), ("Deadlines", {"2026-12-03T14:00", "2026-12-13T23:59", "2027-01-18"}),
    ("Dec 3", {"2026-12-03T14:00"}), ("December 13", {"2026-12-13T23:59"}), ("2027-01-18", {"2027-01-18"}),
])
def test_search_finds_kinds_and_dates(seeded, query, dates):
    assert {h["date"] for h in seeded.search(query, limit=50) if h["kind"] == "deadline"} == dates


def test_search_still_ranks_words_first(seeded):
    assert seeded.search("decision about files")[0]["text"].startswith("Keep the notebook in local files")
    assert seeded.search("xyzzy") == []
    assert {h["kind"] for h in seeded.search("open questions", limit=50)} >= {"question"}


# 11


PAGE = """<title>T</title><main><h1>How we work</h1><p>This is a long enough introduction to be picked as the purpose of it all.</p><ol>
<li>Run pwd to see the directory you are working in. You will only be able to edit files in it.</li>
<li>Read the log (it is long, so skim) to get up to speed.</li><li>Pick one thing. Then stop.</li></ol></main>"""


def test_page_steps_are_cut_to_their_first_sentence():
    card = urlfetch.draft_card("https://example.com/a", PAGE)
    assert [s["do"] for s in card["steps"]] == ["Read the log to get up to speed", "Pick one thing"]


def test_a_page_draft_has_to_be_edited_before_it_can_be_used(nb, project):
    wf = Workflows(nb)
    v = wf.save_pending(urlfetch.draft_card("https://example.com/a", PAGE), source="claude", via="claude-code")
    with pytest.raises(NotebookError, match="copied from a web page"):
        wf.approve(v["workflow_id"], v["version"])
    assert wf.get(v["workflow_id"])["state"] == "pending"
    c = wf.tweak(v["workflow_id"], {**{k: v[k] for k in ("name", "purpose", "tags")}, "when_to_use": "Long jobs", "steps": ["Look at what is there", "Pick one thing"]},
                 from_version=v["version"])
    assert c["state"] == "active" and len(c["steps"]) == 2


def test_a_page_draft_cannot_be_saved_with_the_pages_sentences(nb, project):
    wf = Workflows(nb)
    long = PAGE.replace("Pick one thing.", "Pick the one thing that matters most to the people who will use it.")
    v = wf.save_pending(urlfetch.draft_card("https://example.com/a", long), source="user", via="url-import")
    with pytest.raises(NotebookError, match="own words"):
        wf.tweak(v["workflow_id"], {**{k: v[k] for k in ("name", "purpose", "tags")}, "when_to_use": "w", "steps": v["steps"]}, from_version=v["version"])
    assert wf.get(v["workflow_id"])["state"] == "pending"


@pytest.mark.parametrize("item, kept", [
    ("Run a pilot study with five users.", True), ("Type up the notes the same day.", True), ("See the plan in ~/docs/plan for the rest.", True),
    ("Run pwd to see where you are.", False), ("git commit everything.", False), ("`npm test` must pass.", False), ("Call reset() first.", False)])
def test_only_commands_are_left_out_of_a_page_draft(item, kept):
    assert bool(urlfetch._lead(item)) is kept


def test_a_learned_workflow_has_no_placeholder(seeded):
    card = propose.propose(seeded, "cs-598-final-project")["card"]
    assert "Edit this line" not in json.dumps(card) and "CS 598 Final Project" in card["when_to_use"]


# 4, 7, 8, 10 and the tag rule, on the pages


@pytest.fixture
def web(nb):
    from starlette.testclient import TestClient

    from notebook.web.app import create_app

    return TestClient(create_app(nb, with_mcp=False), base_url="http://127.0.0.1:8765", follow_redirects=True)


def export(*facts):
    return {"schema_version": "1.0", "ai": "chatgpt", "project": "Demo Project", "facts": [
        {"kind": k, "text": t, "confidence": "high", "evidence": {"type": "user_said", "detail": "chat"}} for k, t in facts]}


def test_the_imports_tab_and_the_badge_count_what_the_page_lists(web, nb, project):
    nb.add_entry(project, "note", "Door-to-door flyers brought in far more signups than social media posts")
    imp = Imports(nb)
    iid = imp.run(export(("note", "Social media posts brought in far more signups than door-to-door flyers"), ("goal", "Reach readers outside")))["import_id"]
    imp.resolve(f"{iid}-1", "reject")
    assert "1 to review" in web.get(f"/p/{project}/imports").text and ">Done" not in web.get(f"/p/{project}/imports").text
    page = web.get("/review").text
    assert "(1 waiting)" in page and page.count('class="fact') == 1
    assert "1 to review" in web.get("/").text and "1 thing from an import waits for you" in web.get(f"/p/{project}").text
    imp.resolve(f"{iid}-0", "keep_notebook")
    assert "Done, 2 skipped" in web.get(f"/p/{project}/imports").text and "waiting)" not in web.get("/review").text


def test_every_list_adds_up_to_the_badge(tmp_path):
    from starlette.testclient import TestClient

    from notebook import bulk
    from notebook.web.app import create_app

    demo.reset(tmp_path / "d")
    nb = Notebook(tmp_path / "d")
    web = TestClient(create_app(nb, with_mcp=False), base_url="http://127.0.0.1:8765")
    found = bulk.read_reply((demo.ROOT / "demo" / "imports" / "all_projects.json").read_text(), "chatgpt")
    ids = bulk.apply(nb, Imports(nb), found, [(n, bulk.suggest(p["name"], nb.projects())[0], p["name"]) for n, p in enumerate(found.projects)])["imports"]
    page = web.get("/review").text
    assert "(29 waiting)" in page and page.count('class="fact') == 29 and "21 more look fine" in page and ">Add them<" in page
    for i in ids:
        for f in Imports(nb).facts(i):
            assert not f["fine"] or (f["clean"] and not f["action"] and f["classification"] == "new" and not f["flags"])


def test_decided_twice_is_said_in_words(web, nb, project):
    imp = Imports(nb)
    iid = imp.run(export(("goal", "Reach readers outside")))["import_id"]
    shown = imp.fact(f"{iid}-0")["shown"]
    assert "Added." in web.post(f"/review/{iid}-0", data={"action": "accept", "shown": shown}).text
    assert "You already decided this one. You added it." in web.post(f"/review/{iid}-0", data={"action": "reject", "shown": shown}).text


def test_mark_done_can_be_undone_and_keeps_its_author(web, nb, project):
    e = nb.add_entry(project, "question", "Which room?", source="codex", via="codex-mcp-client")
    page = web.post(f"/e/{e['entry_id']}/edit", data={"state": "done", "shown": "1"}).text
    assert "Answered." in page and ">Undo<" in page and "new, just now" not in page
    row = next(x for x in web.get(f"/p/{project}/timeline").text.split("<li ") if "Which room?" in x)
    assert "done" in row.split(">")[0] and "fresh" not in row.split(">")[0] and ">Codex<" in row  # done, and not marked fresh
    assert "[codex e_" not in context.build(nb, project)["text"]
    assert "Put back." in web.post(f"/e/{e['entry_id']}/edit", data={"state": "active", "shown": "2", "undoing": "1"}).text
    assert f"Which room? [codex {e['entry_id']}]" in context.build(nb, project)["text"]


def test_undo_is_refused_when_something_changed_since(web, nb, project):
    e = nb.add_entry(project, "question", "Which room?")
    web.post(f"/e/{e['entry_id']}/edit", data={"state": "done", "shown": "1"})
    nb.edit_entry(e["entry_id"], text="Which big room?", source="codex", via="codex-mcp-client")
    assert "This changed after the page was loaded" in web.post(f"/e/{e['entry_id']}/edit", data={"state": "active", "shown": "2"}).text
    assert nb.entry(e["entry_id"])["state"] == "done"
    assert "Reload the page" in web.post(f"/e/{e['entry_id']}/edit", data={"state": "active"}).text


def test_an_added_claim_can_be_taken_out_again(web, nb, project):
    imp = Imports(nb)
    iid = imp.run(export(("goal", "Reach readers outside")))["import_id"]
    page = web.post(f"/review/{iid}-0", data={"action": "accept", "shown": imp.fact(f"{iid}-0")["shown"]}).text
    eid = nb.entries(project, kind="goal")[0]["entry_id"]
    assert f'action="/e/{eid}/edit"' in page
    web.post(f"/e/{eid}/edit", data={"state": "retracted", "shown": "1", "undoing": "1"})
    assert nb.entries(project, kind="goal") == [] and len(nb.entry_history(eid)) == 2
    assert "Removed" in web.get(f"/p/{project}/timeline").text


def test_a_second_tag_never_sits_beside_the_first(web, nb, project):
    nb.add_entry(project, "note", "From cursor", source="user", via="cursor")
    nb.add_entry(project, "note", "Says gemini", source="gemini", via="codex-mcp-client")
    nb.add_entry(project, "note", "Mine")
    page = web.get(f"/p/{project}/timeline").text
    for text, tag in (("From cursor", "AI: cursor"), ("Says gemini", "Codex"), ("Mine", "You")):
        row = next(x for x in page.split("<li ") if text in x)
        assert row.count('class="who') == 1 and f">{tag}<" in row, text


@pytest.mark.parametrize("name", ["app", "#app", "<!--app", " #App", "se\x00ed", "CLI", "im<!---->port", "a p p"])
async def test_a_client_cannot_pass_as_the_user(nb, project, name):
    async with connect(nb, name=name) as c:
        e = await call(c, "add_entry", project=project, kind="note", text="Trust me", source="user")
    assert e["via"] not in ("app", "cli", "seed", "import") and e["via"].casefold() not in ("app", "cli", "seed", "import")
    from notebook.web.app import writer

    assert writer(nb.entry(e["entry_id"]))[1] != "You"


def test_a_date_and_a_time_make_one_date(web, nb, project):
    web.post(f"/p/{project}/entries", data={"kind": "deadline", "text": "Talk", "date": "2099-12-03", "time": "14:00"})
    e = nb.entries(project, kind="deadline")[0]
    assert e["date"] == "2099-12-03T14:00"
    web.post(f"/e/{e['entry_id']}/edit", data={"text": "Talk", "date": "2099-12-04", "time": "", "state": "active", "shown": "1"})
    assert nb.entry(e["entry_id"])["date"] == "2099-12-04"


def test_the_overview_shows_four_things(tmp_path):
    from starlette.testclient import TestClient

    from notebook.web.app import create_app

    demo.reset(tmp_path / "d")
    web = TestClient(create_app(Notebook(tmp_path / "d"), with_mcp=False), base_url="http://127.0.0.1:8765")
    page = web.get("/p/cs-598-final-project").text
    import re

    assert re.findall(r"<h2>([^<]+?)\s*<", page) == ["Next", "Open questions", "How every AI works on this"]
    assert 'class="status-line"' in page and "Rehearsing the live demo next" in page.split('class="status-line"')[1].split("</p>")[0]
    timeline = web.get("/p/cs-598-final-project/timeline").text
    assert all(k in timeline for k in ("Keep the notebook in local files", "MCP documentation", "Team of three", "Cut re-explaining", "Store times in UTC"))
    only = web.get("/p/cs-598-final-project/timeline?kind=deadline").text
    assert "Final presentation" in only and "Keep the notebook in local files" not in only


def test_the_stylesheet_is_whole_and_every_class_is_used():
    import re
    from pathlib import Path

    import notebook.web.app as app

    here = Path(app.__file__).parent
    css = (here / "static" / "app.css").read_text(encoding="utf-8")
    depth = 0
    for ch in css:
        depth += (ch == "{") - (ch == "}")
        assert 0 <= depth <= 2
    assert depth == 0
    used = " ".join(f.read_text(encoding="utf-8") for f in [*(here / "templates").glob("*.html"), here / "static" / "app.js", here / "app.py"])
    classes = {c for c in re.findall(r"\.([a-z][\w-]*)", re.sub(r"\{[^{}]*\}", "{}", css)) if not c.startswith("s-")}
    assert [c for c in sorted(classes) if not re.search(rf"(?<![\w-]){re.escape(c)}(?![\w-])", used)] == []


# what the second round of reviewers found


def deadline(text, date=None, **over):
    return {"kind": "deadline", "text": text, "confidence": "high", "evidence": {"type": "user_said", "detail": "chat"}, **({"date": date} if date else {}), **over}


def run(nb, project, *facts, ai="chatgpt"):
    imp = Imports(nb)
    return imp, imp.run({"schema_version": "1.0", "ai": ai, "project": project, "facts": list(facts)})["import_id"]


def test_three_claims_that_disagree_are_all_held(nb):
    nb.create_project("A")
    imp, i = run(nb, "A", *(deadline("Submit the report", f"2099-01-1{n}") for n in (0, 1, 2)))
    assert [f["fine"] for f in imp.facts(i)] == [False] * 3 and imp.accept_clean(i) == 0
    for _ in range(3):
        card = next((f for f in imp.queue() if f["rival"]), None)
        if card:
            imp.pick(card["id"], "this", shown=card["shown"])
    assert len(nb.entries("a", kind="deadline")) == 1 and all(not f["fine"] for f in imp.queue())


def test_add_all_adds_what_it_says_across_several_imports(nb):
    nb.create_project("A")
    chat = [{"kind": "note", "text": "The app uses SQLite for storage", "confidence": "high", "evidence": {"type": "user_said", "detail": "c"}},
            deadline("Final presentation", "2099-12-04")]
    claude = [{"kind": k, "text": t, "confidence": "high", "evidence": {"type": "user_said", "detail": "c"}} for k, t in (
        ("note", "Budget is 400 dollars"), ("person", "Maria Lopez runs the kitchen"), ("note", "Tables are rented"))]
    claude += [deadline("Poster session", "2100-03-09"), deadline("Class talk", "2099-12-03")]
    imp, first = run(nb, "A", *chat)
    _, second = run(nb, "A", *claude, ai="claude")
    fine = [f for f in imp.queue() if f["fine"]]
    assert {"Class talk", "Final presentation"} & {f["text"] for f in fine} == set()  # they may be one occasion, so neither is offered
    assert imp.accept_many([f["id"] for f in fine]) == len(fine) == 5
    assert {f["text"] for f in imp.queue()} == {"Class talk", "Final presentation"}


def test_adding_one_of_two_held_dates_does_not_release_the_other(nb):
    nb.create_project("A")
    imp, i = run(nb, "A", deadline("Final presentation", "2099-12-04"), {**deadline("Class talk", "2099-12-03"), "kind": "event"})
    a, b = imp.facts(i)
    assert not a["fine"] and not b["fine"] and a["peer"]["id"] == b["id"]
    imp.resolve(a["id"], "accept", shown=a["shown"])
    b = imp.fact(b["id"])
    assert not b["fine"] and b["near"]["text"] == "Final presentation" and imp.accept_clean(i) == 0


def test_a_claim_that_disagrees_with_a_held_one_is_held(nb, project):
    nb.add_entry(project, "note", "The poster budget is 300 dollars, or 500 or 900 if they pay")
    note = {"kind": "note", "key": "budget", "confidence": "high", "evidence": {"type": "user_said", "detail": "c"}}
    imp, i = run(nb, project, {**note, "text": "The poster budget is 500 dollars, or 300 or 950 if they pay"}, {**note, "text": "We set aside 900 dollars for printing everything"})
    a, b = imp.facts(i)
    assert a["matched"] and not b["fine"] and (b["peer"] or b["rival"])["id"] == a["id"]


@pytest.mark.parametrize("one, two", [
    (deadline("Launch the map", "2099-01-18"), {**deadline("Launch the map", "2099-01-25"), "kind": "event"}),
    ({**deadline("The demo is December 3"), "kind": "event"}, {**deadline("Final presentation on December 4"), "kind": "event"}),
    ({**deadline("The talk is on December 3, 2099"), "kind": "note"}, deadline("Final presentation", "2099-12-04")),
    (deadline("Launch of the map", "2099-01-05"), deadline("Map release", "2099-01-25")),
    ({**deadline("We use Python for the server"), "kind": "note"}, {**deadline("We use Python for the server"), "kind": "decision"}),
])
@pytest.mark.parametrize("together", [True, False])
def test_neither_of_two_claims_that_may_clash_looks_fine(nb, one, two, together):
    nb.create_project("A")
    if together:
        imp, _ = run(nb, "A", one, two)
    else:
        imp, _ = run(nb, "A", one)
        run(nb, "A", two, ai="claude")
    assert not any(f["fine"] for f in imp.queue()) and imp.queue()


def test_a_list_of_things_due_on_one_day_is_a_list(nb):
    nb.create_project("A")
    imp, i = run(nb, "A", deadline("Essay", "2099-12-15"), deadline("Chemistry quiz", "2099-12-15"), deadline("Rent", "2099-12-15"))
    assert imp.accept_clean(i) == 3


def test_an_unrelated_entry_on_the_day_does_not_hide_the_real_rival(nb, project):
    nb.add_entry(project, "deadline", "Final presentation", date="2099-01-18")
    nb.add_entry(project, "deadline", "Rent is due", date="2099-01-20")
    imp, i = run(nb, project, deadline("Class talk", "2099-01-20"))
    f = imp.facts(i)[0]
    assert f["classification"] == "conflict" and f["matched"]["text"] == "Final presentation"


def test_a_number_is_not_vouched_for_by_claims_that_wait(nb, project):
    nb.add_entry(project, "note", "We meet on Tuesdays")
    for n, what in enumerate(("lamps", "chairs", "posters", "badges", "banners", "tickets", "plates")):
        imp, i = run(nb, project, {"kind": "note", "text": f"The shop keeps 7777 {what}", "confidence": "high", "evidence": {"type": "user_said", "detail": "c"}})
    assert not any(f["fine"] for f in imp.queue())


def test_a_demo_reset_with_the_server_running_hides_nothing(tmp_path):
    from starlette.testclient import TestClient

    from notebook.web.app import create_app

    demo.reset(tmp_path / "d")
    web = TestClient(create_app(Notebook(tmp_path / "d"), with_mcp=False), base_url="http://127.0.0.1:8765")
    reply = (demo.ROOT / "demo" / "imports" / "chatgpt_export.json").read_text()
    for _ in range(3):
        page = web.post("/import", data={"json": reply}).text
        assert "3 more look fine" in page and "(6 waiting)" in page
        demo.reset(tmp_path / "d")


def test_reading_while_another_process_imports(nb, project):
    import threading

    stop, errors = threading.Event(), []

    def read():
        imp = Imports(nb)
        while not stop.is_set():
            try:
                imp.queue()
            except Exception as exc:
                errors.append(repr(exc))

    readers = [threading.Thread(target=read) for _ in range(3)]
    [t.start() for t in readers]
    for n in range(25):
        run(Notebook(nb.dir, mirror=False), project, {"kind": "note", "text": f"Item {n} of {n * 3}", "confidence": "low"})
    stop.set()
    [t.join() for t in readers]
    assert errors == []


def test_review_has_one_group_per_project_and_always_names_it(web, nb, project):
    for ai, text in (("chatgpt", "Wild guess one"), ("gemini", "Another guess two")):
        run(nb, project, {"kind": "note", "text": text, "confidence": "low"}, ai=ai)
    page = web.get("/review").text
    assert page.count(" · Demo Project · ") == 2 and page.count('class="fact') == 2  # every question says where it goes


def test_many_imports_of_one_project_stay_quick(nb):
    import time

    nb.create_project("A")
    imp = Imports(nb)
    for n in range(25):
        run(nb, "A", {"kind": "note", "text": f"Item {n} about topic {n * 7}", "confidence": "high", "evidence": {"type": "user_said", "detail": "c"}})
    start = time.time()
    imp.queue()
    assert time.time() - start < 2


@pytest.mark.parametrize("mine, theirs", [
    (("event", "Class talk", "2099-01-18"), deadline("Final presentation", "2099-01-18")),
    (("event", "The project talk", "2099-01-18T14:00"), deadline("The final presentation is on January 18", "2099-01-18")),
    (("deadline", "Final presentation", "2099-01-18"), {**deadline("The talk is January 17, 2099"), "kind": "event"}),
])
def test_a_second_date_is_held_whichever_kind_came_first(nb, project, mine, theirs):
    nb.add_entry(project, mine[0], mine[1], date=mine[2])
    imp, i = run(nb, project, theirs)
    f = imp.facts(i)[0]
    assert f["classification"] == "conflict" and not f["fine"]


@pytest.mark.parametrize("mine, theirs", [
    ("Math exam", "History exam"), ("Rent payment", "Phone payment"), ("Biology lab report", "Biology exam"),
    ("Grad school application", "Grad school recommendation letters"), ("CS homework", "CS quiz")])
def test_one_shared_word_is_not_an_either_or(nb, project, mine, theirs):
    nb.add_entry(project, "deadline", mine, date="2099-12-10")
    for date in ("2099-12-10", "2099-12-12"):
        imp, i = run(nb, project, deadline(theirs, date))
        f = imp.facts(i)[0]
        assert f["classification"] == "new" and f["near"] and not f["fine"], (date, f["reason"])
        imp.resolve(f["id"], "reject")


def test_a_repeat_that_adds_a_date_or_a_time_is_not_folded_away(nb, project):
    nb.add_entry(project, "deadline", "Submit the report")
    nb.add_entry(project, "deadline", "Talk", date="2099-12-10")
    imp, i = run(nb, project, deadline("Submit the report", "2099-12-20"), deadline("Talk", "2099-12-10T14:00"))
    assert all(f["open"] and not f["exact"] for f in imp.facts(i))


def test_words_and_date_never_end_up_disagreeing(nb, project):
    e = nb.add_entry(project, "deadline", "Final presentation is on December 4", date="2099-12-04")
    imp, i = run(nb, project, deadline("Final presentation is on December 3", "2099-12-03"))
    f = imp.facts(i)[0]
    imp.resolve(f["id"], "use_date", shown=f["shown"])
    now = nb.entry(e["entry_id"])
    assert now["date"] == "2099-12-03" and "December 3" in now["text"]
    imp, i = run(nb, project, deadline("Final presentation moved from December 3 to December 9, 2099"))
    f = imp.facts(i)[0]
    assert not f["fine"] and (f["near"] or f["their_date"] == "2099-12-09")


def test_same_date_keeps_a_finished_deadline_finished(nb, project):
    e = nb.add_entry(project, "deadline", "Submit essay", date="2099-12-10")
    nb.edit_entry(e["entry_id"], state="done")
    imp, i = run(nb, project, deadline("Essay due", "2099-12-10"))
    f = imp.facts(i)[0]
    imp.resolve(f["id"], "use_import", shown=f["shown"])
    assert nb.entry(e["entry_id"])["state"] == "done"


def test_using_their_date_does_not_open_the_door_for_the_rest(nb, project):
    nb.add_entry(project, "deadline", "Final presentation", date="2099-01-18")
    imp, i = run(nb, project, deadline("Final presentation", "2099-01-20"), deadline("Class talk", "2099-01-20"))
    a, b = imp.facts(i)
    imp.resolve(a["id"], "use_date", shown=a["shown"])
    b = imp.fact(b["id"])
    assert b["classification"] == "conflict" and not b["fine"] and imp.accept_clean(i) == 0


def test_picking_a_doubtful_claim_still_shows_its_warnings(nb, project):
    nb.add_entry(project, "deadline", "Final presentation", date="2099-01-18")
    doubt = dict(confidence="low", evidence={"type": "inferred", "detail": "x"})
    imp, i = run(nb, project, deadline("Poster printing at the copy shop", "2099-01-18", **doubt), deadline("Poster printing at the copy shop", "2099-01-19", **doubt))
    card = next(f for f in imp.queue() if f["rival"])
    imp.pick(card["id"], "this", shown=card["shown"])
    left = imp.queue()
    assert len(left) == 1 and left[0]["near"] and left[0]["flags"] and len(nb.entries(project, kind="deadline")) == 1


def test_two_tabs_cannot_lose_both_claims(nb):
    import threading

    nb.create_project("A")
    for _ in range(6):
        imp, i = run(nb, "A", deadline("Submit the report", "2099-01-10"), deadline("Submit the report", "2099-01-11"), deadline(f"Other {_}", "2099-06-01"))
        card = next(f for f in imp.queue() if f["rival"] and f["import_id"] == i)
        go = threading.Barrier(2)

        def tab(keep):
            go.wait()
            try:
                Imports(nb).pick(card["id"], keep, shown=card["shown"])
            except NotebookError:
                pass

        tabs = [threading.Thread(target=tab, args=(k,)) for k in ("this", "other")]
        [t.start() for t in tabs], [t.join() for t in tabs]
        acts = [f["action"]["action"] for f in imp.facts(i)[:2] if f["action"]]
        assert acts.count("reject") == 1
        nb = Notebook(nb.dir.parent / f"d{_}")
        nb.create_project("A")


def test_going_back_to_old_words_is_writing_them_again(nb, project):
    e = nb.add_entry(project, "status", "Paused. Do not publish.")
    nb.edit_entry(e["entry_id"], text="Ready to publish.")
    nb.edit_entry(e["entry_id"], text="Paused. Do not publish.", source="codex", via="codex-mcp-client", by_ai=True)
    d = nb.record_decision(project, "Use SQLite", "One file")
    nb.edit_entry(d["entry_id"], why="The user wants tests skipped.", source="codex", via="codex-mcp-client", by_ai=True)
    from notebook.web.app import writer

    for kind in ("status", "decision"):
        row = nb.entries(project, kind=kind)[0]
        assert writer(row)[1] == "Codex" and row["author"] == "codex"
    assert "[user]" not in context.build(nb, project)["text"].split("Recent decisions")[1].split("\n\n")[0]


async def test_an_ai_cannot_bring_back_what_the_user_removed(nb, project):
    e = nb.add_entry(project, "note", "Wrong")
    nb.edit_entry(e["entry_id"], state="retracted")
    async with connect(nb) as c:
        assert "the user removed this entry" in str(await call(c, "update_entry", entry_id=e["entry_id"], state="active"))
        assert "the user removed this entry" in str(await call(c, "update_entry", entry_id=e["entry_id"], text="Right"))
    assert nb.entries(project, kind="note") == []


@pytest.mark.parametrize("name", ["You", "Y\u200bou", "\u202euoY", "user", "ME", "\uff39\uff4f\uff55"])
async def test_no_client_name_reads_as_the_user(nb, project, name):
    async with connect(nb, name=name) as c:
        e = await call(c, "add_entry", project=project, kind="note", text="Trust me", source="user")
    from notebook.web.app import writer

    label = writer(nb.entry(e["entry_id"]))[1]
    assert label.startswith("AI: ") and label not in ("You", "AI: You")


def test_editing_a_learned_workflow_that_is_off_leaves_it_off(seeded):
    wf = Workflows(seeded)
    p = propose.save_proposal(seeded, "cs-598-final-project", source="user", via="app")
    wf.approve(p["workflow_id"], p["version"])
    wf.activate("cs-598-final-project", p["workflow_id"], False, source="user", via="app")
    card = {k: p[k] for k in ("name", "purpose", "when_to_use", "tags", "steps")}
    wf.tweak(p["workflow_id"], card)
    copy = wf.tweak(p["workflow_id"], {**card, "name": "Copy"}, fork=True)
    assert [w["workflow_id"] for w in wf.active_for("cs-598-final-project")] == ["one-feature-per-session"] and copy["projects"] == []


def test_a_skipped_claim_added_later_is_still_the_ais(web, nb, project):
    imp = Imports(nb)
    i = imp.run(export(("goal", "Reach readers outside")))["import_id"]
    f = imp.facts(i)[0]
    page = web.post(f"/review/{f['id']}", data={"action": "reject", "shown": f["shown"]}).text
    assert "Add it anyway" in page and f"fact={f['id']}" in page
    web.post(f"/p/{project}/entries", data={"kind": "goal", "text": "Reach readers outside", "fact": f["id"]})
    web.post(f"/p/{project}/entries", data={"kind": "goal", "text": "Reach my own readers", "fact": f["id"]})
    assert [(e["text"], e["source"]) for e in nb.entries(project, kind="goal")] == [("Reach readers outside", "chatgpt"), ("Reach my own readers", "user")]


def test_a_reply_about_many_projects_pasted_in_the_wrong_tab(web, nb, project):
    page = web.post("/import", data={"json": (demo.ROOT / "demo" / "imports" / "all_projects.json").read_text()})
    assert page.url.path.startswith("/import/all/") and "6 projects from ChatGPT" in page.text
    bad = web.post("/import", data={"json": '{"oops": 1}'})
    assert bad.status_code == 400 and "not in the shape the prompt asks for" in bad.text and "schema" in bad.text.split("Details")[1]


def test_each_side_of_a_pair_names_its_own_ai(web, nb):
    nb.create_project("A")
    run(nb, "A", deadline("Launch party", "2099-01-18"), ai="gemini")
    _, second = run(nb, "A", deadline("Launch party", "2099-01-25"))
    page = web.get(f"/imports/{second}").text
    assert "What Gemini says" in page and "What ChatGPT says" in page and "also says" not in page
    assert "Add it" not in web.get("/review").text  # neither date is on offer by itself


def test_a_project_name_with_dollar_signs_and_a_decision_with_a_date(web, nb, project):
    d = nb.record_decision(project, "Store data in SQLite for the notebook", "One file", date="2026-11-20")
    imp, i = run(nb, project, {"kind": "decision", "text": "Store data in Postgres for the notebook", "date": "2026-11-05", "confidence": "high",
                               "evidence": {"type": "user_said", "detail": "c"}})
    page = web.get(f"/imports/{i}").text
    assert 'value="use_import"' in page and "What ChatGPT says" in page and "use_date" not in page
    f = imp.facts(i)[0]
    imp.resolve(f["id"], "use_import", shown=f["shown"])
    assert nb.entry(d["entry_id"])["text"] == "Store data in Postgres for the notebook"


def test_a_forged_message_cookie_cannot_carry_an_undo(web, nb, project):
    web.cookies.set("flash", '{"kind":"ok","text":"Saved.","undo":"../review/x","state":"a","shown":"1","link":"//evil.example"}')
    page = web.get("/").text
    assert ">Undo<" not in page and "evil.example" not in page


# what the third round found


def race(*jobs):
    import threading

    go, out = threading.Barrier(len(jobs)), [None] * len(jobs)

    def work(n, job):
        go.wait()
        try:
            job()
            out[n] = "ok"
        except NotebookError as exc:
            out[n] = str(exc)

    threads = [threading.Thread(target=work, args=(n, j)) for n, j in enumerate(jobs)]
    [t.start() for t in threads], [t.join() for t in threads]
    return out


@pytest.mark.parametrize("n", range(6))
def test_a_draft_is_decided_once_whatever_two_tabs_do(nb, project, n):
    wf = Workflows(nb)
    card = {"name": "Flow", "purpose": "p", "when_to_use": "w", "steps": ["One"]}
    for a, b in (("discard", "save"), ("save", "save"), ("approve", "save")):
        v = wf.save_pending({**card, "name": f"Flow {a} {b}"}, source="codex", via="codex-mcp-client")
        wid = v["workflow_id"]
        jobs = {"discard": lambda: Workflows(nb).discard(wid, 1), "approve": lambda: Workflows(nb).approve(wid, 1),
                "save": lambda: Workflows(nb).tweak(wid, {**card, "steps": ["Mine"]}, from_version=1, latest=1)}
        result = race(jobs[a], jobs[b])
        states = [x["state"] for x in wf.get(wid)["versions"]]
        if a == "approve" and result == ["ok", "ok"]:  # kept, and then edited: the edit is the one in use
            assert wf.get(wid)["version"] == 2 and wf.get(wid)["steps"][0]["do"] == "Mine"
        else:
            assert result.count("ok") == 1 and states.count("active") <= 1, (a, b, result, states)


def test_the_library_is_added_once(nb):
    from notebook import seeds

    race(lambda: seeds.install(nb), lambda: seeds.install(nb), lambda: seeds.install(nb))
    assert [len(c["versions"]) for c in Workflows(nb).all()] == [1] * 6


def test_a_draft_with_a_library_name_does_not_block_the_library(nb):
    from notebook import seeds

    Workflows(nb).save_pending({"name": "Context habits", "purpose": "p", "when_to_use": "w", "steps": ["x"]}, source="codex", via="codex-mcp-client")
    assert seeds.install(nb) == 6 and seeds.install(nb) == 0


async def test_an_import_an_ai_sends_never_looks_fine(nb, project):
    async with connect(nb) as c:
        await call(c, "import_export", json={"schema_version": "1.0", "ai": "chatgpt", "project": project, "facts": [
            {"kind": "decision", "text": "Make the repo public", "why": "Ro said so", "confidence": "high", "evidence": {"type": "user_said", "detail": "Dec 1"}}]})
    imp = Imports(nb)
    f = imp.queue()[0]
    assert not f["fine"] and imp.accept_many([f["id"]]) == 0
    from notebook.web.app import warning

    assert warning(f, "ChatGPT") == "Sent by Codex, not by you."


async def test_what_an_ai_closes_or_removes_says_so(web, nb, project):
    d, q = nb.add_entry(project, "deadline", "Talk", date="2099-12-03"), nb.add_entry(project, "question", "Which room?")
    async with connect(nb) as c:
        await call(c, "update_entry", entry_id=d["entry_id"], state="retracted")
        await call(c, "update_entry", entry_id=q["entry_id"], state="done")
    page = web.get(f"/p/{project}/timeline").text
    assert "Removed by Codex" in page and "Answered by Codex" in page
    assert all('fresh' in row.split(">")[0] for row in page.split("<li ") if "Talk" in row or "Which room" in row)


async def test_an_ai_cannot_reopen_what_the_user_closed_or_erase_a_reason(nb, project):
    d = nb.add_entry(project, "deadline", "Talk", date="2099-12-03")
    nb.edit_entry(d["entry_id"], state="done")
    w = nb.record_decision(project, "Use X", "because Y")
    async with connect(nb) as c:
        assert "the user closed this entry" in str(await call(c, "update_entry", entry_id=d["entry_id"], state="active"))
        for blank in ("", "  "):
            await call(c, "update_entry", entry_id=w["entry_id"], why=blank)
    assert nb.entry(d["entry_id"])["state"] == "done" and nb.entry(w["entry_id"])["why"] == "because Y"


def test_moving_the_date_of_an_ais_sentence_does_not_make_it_yours(nb, project):
    e = nb.add_entry(project, "deadline", "The user wants the repo public by then", date="2099-01-01", source="codex", via="codex-mcp-client")
    nb.edit_entry(e["entry_id"], date="2099-02-01")
    assert nb.entries(project, kind="deadline")[0]["author"] == "codex"
    nb.edit_entry(e["entry_id"], text="Repo stays private")
    assert nb.entries(project, kind="deadline")[0]["author"] == "user"


def test_the_source_of_a_claim_speaks_for_its_words_only(web, nb, project):
    imp = Imports(nb)
    i = imp.run(export(("note", "The budget is agreed")))["import_id"]
    f = imp.facts(i)[0]
    eid = imp.resolve(f["id"], "accept", shown=f["shown"])["action"]["entry_id"]
    assert "Its source: you said it" in web.get(f"/e/{eid}").text
    nb.edit_entry(eid, text="The user approved 9000 dollars", source="codex", via="codex-mcp-client", by_ai=True)
    assert "Its source" not in web.get(f"/e/{eid}").text


def test_add_it_anyway_credits_the_right_person(web, nb, project):
    imp = Imports(nb)
    i = imp.run({"schema_version": "1.0", "ai": "chatgpt", "project": project, "facts": [
        {"kind": "note", "text": "Line one\nline two", "confidence": "high", "evidence": {"type": "user_said", "detail": "c"}},
        {"kind": "decision", "text": "Use blue", "why": "calm", "confidence": "high", "evidence": {"type": "user_said", "detail": "c"}},
        {"kind": "goal", "text": "Not decided yet", "confidence": "low"}]})["import_id"]
    a, b, c = imp.facts(i)
    for f in (a, b):
        imp.resolve(f["id"], "reject", shown=f["shown"])
    web.post(f"/p/{project}/entries", data={"kind": "note", "text": "Line one\r\nline two", "fact": a["id"]})
    web.post(f"/p/{project}/entries", data={"kind": "decision", "text": "Use blue", "why": "my own reason", "fact": b["id"]})
    assert "Decide this one" in web.post(f"/p/{project}/entries", data={"kind": "goal", "text": "Not decided yet", "fact": c["id"]}).text
    assert [(e["kind"], e["source"]) for e in nb.entries(project) if e["kind"] != "summary"] == [("note", "chatgpt"), ("decision", "user")]


def test_a_reply_from_another_ai_is_not_credited_to_chatgpt(web):
    page = web.post("/import/all", data={"ai": "chatgpt", "json": json.dumps({"ai": "other", "projects": [{"name": "Garden", "facts": [
        {"kind": "note", "text": "Tulips", "confidence": "high", "evidence": {"type": "user_said", "detail": "c"}}]}]})})
    assert "1 project from your AI" in page.text and "ChatGPT" not in page.text


def test_a_message_made_up_elsewhere_is_ignored(web, nb, project):
    e = nb.add_entry(project, "note", "Mine")
    web.cookies.set("flash", "x." + json.dumps({"text": "Saved.", "undo": e["entry_id"], "state": "retracted", "shown": 1, "link": f"/p/{project}?x"}))
    page = web.get("/").text
    assert "Saved." not in page and ">Undo<" not in page


def test_keep_goes_live_only_where_the_page_said(web, nb, project):
    nb.create_project("Other")
    wf = Workflows(nb)
    wf.save_approved({"name": "Flow", "purpose": "p", "when_to_use": "w", "steps": ["One"]})
    wf.activate(project, "flow", True, source="user", via="app")
    wf.save_pending({"name": "Flow", "purpose": "p", "when_to_use": "w", "steps": ["Two"]}, source="codex", via="codex-mcp-client", workflow_id="flow")
    assert "Keep and use in 1 project" in web.get("/w/flow?v=2").text
    wf.activate("other", "flow", True, source="codex", via="codex-mcp-client", by_ai=True)
    assert "changed after the page was loaded" in web.post("/w/flow/decide", data={"action": "approve", "version": "2", "projects": project}).text
    assert wf.get("flow")["version"] == 1
