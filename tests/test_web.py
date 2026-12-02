import pytest
from starlette.testclient import TestClient

from notebook import seeds
from notebook.imports import Imports
from notebook.web.app import create_app
from notebook.workflows import Workflows


@pytest.fixture
def web(nb):
    with TestClient(create_app(nb), base_url="http://127.0.0.1:8765") as client:
        yield client


def test_empty_states(web):
    for path, text in [("/", "No projects yet"), ("/review", "Nothing to review"), ("/workflows", "No workflows yet"),
                       ("/search", "Type something"), ("/import", "Paste its reply"), ("/connect", "Claude Code")]:
        r = web.get(path)
        assert r.status_code == 200 and (text in r.text or text.replace("&#39;", "'") in r.text), path


def test_create_project_and_add_every_kind(web, nb):
    r = web.post("/projects", data={"name": "My Trip", "summary": "Plan it"})
    assert "My Trip" in r.text and "Project created" in r.text
    for kind in ("decision", "status", "question", "deadline", "event", "goal", "lesson", "note", "person", "link"):
        r = web.post("/p/my-trip/entries", data={"kind": kind, "text": f"A {kind} here", "why": "because", "date":
                                                 "2099-01-02" if kind in ("decision", "deadline", "event") else ""})
        assert r.status_code == 200 and f"A {kind} here" in r.text, kind
    assert len(nb.entries("my-trip")) == 11


def test_errors_show_on_the_page(web, project):
    r = web.post(f"/p/{project}/entries", data={"kind": "decision", "text": "x", "why": ""},
                 headers={"referer": f"http://127.0.0.1:8765/p/{project}"})
    assert "Why is empty" in r.text and r.url.path == f"/p/{project}"
    r = web.post(f"/p/{project}/entries", data={"kind": "deadline", "text": "x"})
    assert "needs a date" in r.text


def test_edit_and_history(web, nb, project):
    e = nb.add_entry(project, "deadline", "Talk", date="2099-12-02")
    web.post(f"/e/{e['entry_id']}/edit", data={"text": "Talk", "date": "2099-12-03", "state": "active", "shown": "1"})
    r = web.get(f"/e/{e['entry_id']}")
    assert "Dec 2, 2099" in r.text and "Dec 3, 2099" in r.text
    web.post(f"/e/{e['entry_id']}/edit", data={"state": "done", "shown": "2"})
    assert nb.entry(e["entry_id"])["state"] == "done"


@pytest.mark.parametrize("path", ["/p/nope", "/e/nope", "/w/nope", "/imports/nope", "/nothing", "/p/nope/brief",
                                  "/w/nope/diff", "/p/../../etc/passwd"])
def test_missing_pages_are_404(web, path):
    r = web.get(path)
    assert r.status_code == 404 and "Not found" in r.text


def test_tabs(web, nb, project):
    nb.add_entry(project, "note", "hello there")
    assert "hello there" in web.get(f"/p/{project}/timeline").text
    assert "get_session_context" in web.get(f"/p/{project}/brief").text
    assert "No imports yet" in web.get(f"/p/{project}/imports").text


def test_search(web, nb, project):
    nb.add_entry(project, "note", "purple elephant")
    assert "purple elephant" in web.get("/search?q=elephant").text
    assert "Nothing found" in web.get("/search?q=zzzz").text


def test_switch_workflow(web, nb, project):
    seeds.install(nb)
    web.post(f"/p/{project}/activation", data={"workflow": "context-habits", "version": "1", "on": "1"})
    assert [c["workflow_id"] for c in Workflows(nb).active_for(project)] == ["context-habits"]
    assert "Context habits" in web.get(f"/p/{project}").text
    for bad in ({"on": "0"}, {"version": "1"}, {"on": "0", "version": "2"}, {"on": "maybe", "version": "1"}):  # stale or incomplete
        web.post(f"/p/{project}/activation", data={"workflow": "context-habits", **bad})
    assert len(Workflows(nb).active_for(project)) == 1
    web.post(f"/p/{project}/activation", data={"workflow": "context-habits", "version": "1", "on": "0"})
    assert Workflows(nb).active_for(project) == []


def test_import_review_flow(web, nb, project):
    nb.add_entry(project, "deadline", "Talk", date="2099-12-03", key="talk")
    export = ('{"schema_version":"1.0","ai":"chatgpt","project":"Demo Project","facts":['
              '{"kind":"deadline","key":"talk","date":"2099-12-04","text":"Talk","confidence":"high",'
              '"evidence":{"type":"user_said","detail":"chat"}},'
              '{"kind":"goal","text":"Be clear","confidence":"high","evidence":{"type":"user_said","detail":"chat"}},'
              '{"kind":"note","text":"Invented","confidence":"low"}]}')
    r = web.post("/import", data={"json": export})
    assert "Import from ChatGPT" in r.text and "items from" not in r.text and "Which date is right?" in r.text and "1 more looks fine: a goal." in r.text
    imp = Imports(nb)
    iid = imp.imports()[0]["id"]
    assert "Nothing was chosen" in web.post(f"/imports/{iid}/accept-clean").text and nb.entries(project, kind="goal") == []
    r = web.post(f"/imports/{iid}/accept-clean", data={"fact": [f"{iid}-1"]})
    assert "Added 1." in r.text
    r = web.get("/review")
    keep, use = r.text.split('value="keep_notebook"')[1].split("</button>")[0], r.text.split('value="use_date"')[1].split("</button>")[0]
    assert "Dec 3, 2099" in keep and "your notebook" in keep and "Dec 4, 2099" in use and "ChatGPT" in use
    assert "Reload the page" in web.post(f"/review/{iid}-0", data={"action": "use_date"}).text
    web.post(f"/review/{iid}-0", data={"action": "use_date", "shown": imp.fact(f"{iid}-0")["shown"]})
    web.post(f"/review/{iid}-2", data={"action": "reject", "shown": imp.fact(f"{iid}-2")["shown"]})
    assert "Nothing to review" in web.get("/review").text
    assert nb.entries(project, kind="deadline")[0]["date"] == "2099-12-04"


def test_bad_import_keeps_what_was_pasted(web, project):
    r = web.post("/import", data={"json": '{"oops": <b>1</b>}'})
    assert r.status_code == 400 and "broken" in r.text and "&lt;b&gt;1" in r.text


def test_import_by_file(web, project):
    body = '{"schema_version":"1.0","ai":"gemini","project":"Demo Project","facts":[{"kind":"goal","text":"g","confidence":"high"}]}'
    r = web.post("/import", files={"file": ("x.json", body, "application/json")}, data={"json": ""})
    assert "Import from Gemini" in r.text


def test_workflow_pages(web, nb, project):
    seeds.install(nb)
    assert "One feature per session" in web.get("/workflows").text
    r = web.get("/w/one-feature-per-session")
    assert "Done when" in r.text and "anthropic.com" in r.text
    form = {"from_version": "1", "latest": "1", "name": "One feature", "purpose": "p", "when_to_use": "w", "tags": "a",
            "step_do": ["First", "Second", ""], "step_done": ["ok", "", ""]}
    r = web.post("/w/one-feature-per-session/tweak", data=form)
    assert "2 versions" in r.text
    assert "changed after the page was loaded" in web.post("/w/one-feature-per-session/tweak", data=form).text  # a second tab, or a double click
    assert Workflows(nb).get("one-feature-per-session")["latest"] == 2
    d = web.get("/w/one-feature-per-session/diff?a=1&b=2").text
    assert 'class="dr del"' in d and "Second" in d
    web.post("/w/one-feature-per-session/decide", data={"action": "set_current", "version": "1"})
    assert Workflows(nb).get("one-feature-per-session")["version"] == 1
    r = web.post("/workflows", data={**form, "name": "Mine"})
    assert Workflows(nb).get("mine")["source_type"] == "user"


def test_pending_draft_approve_and_discard(web, nb, project):
    wf = Workflows(nb)
    card = dict(name="Draft", purpose="p", when_to_use="w", steps=["s"])
    wf.save_pending(card, source="codex", via="codex-mcp-client")
    assert "Draft" in web.get("/review").text
    assert "No AI gets it until you keep it" in web.get("/w/draft").text
    assert "Reload the page" in web.post("/w/draft/decide", data={"action": "approve"}).text and wf.get("draft")["state"] == "pending"
    web.post("/w/draft/decide", data={"action": "approve", "version": "1"})
    assert wf.get("draft")["state"] == "active"
    wf.save_pending(dict(card, name="Other"), source="codex", via="x")
    web.post("/w/other/decide", data={"action": "discard", "version": "1"})
    assert wf.get("other")["state"] == "discarded"


def test_propose_from_the_project_page(web, nb, project):
    assert "Not enough history" in web.post(f"/p/{project}/propose").text
    for t in ("Read the handout", "Wrote the plan", "Built it", "Tested it", "Fixed a bug"):
        nb.add_entry(project, "event", t)
    r = web.post(f"/p/{project}/propose")
    assert "Keep and turn on" in r.text and "From your timeline" in r.text


def test_big_project_renders(web, nb, project):
    nb.mirror_enabled = False
    for i in range(500):
        nb.add_entry(project, ("note", "event", "decision", "question")[i % 4], f"Entry number {i} " + "word " * 20)
    for path in (f"/p/{project}", f"/p/{project}/timeline", f"/p/{project}/brief", "/"):
        r = web.get(path)
        assert r.status_code == 200 and r.elapsed.total_seconds() < 3, path


def test_claimed_user_text_shows_which_ai_wrote_it(web, nb, project):
    nb.record_decision(project, "Ship it", "ready", source="user", via="codex-mcp-client")
    page = web.get(f"/p/{project}/timeline").text
    row = page.split("Ship it")[1].split("</li>")[0]
    assert 'class="who">Codex<' in row and ">You<" not in row
    e = nb.entries(project, kind="decision")[0]
    assert "your words, through Codex" in web.get(f"/e/{e['entry_id']}").text
