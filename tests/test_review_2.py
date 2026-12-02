"""The findings in docs/reviews/code-review-2.md, as tests."""

import random
import sqlite3
import time

import pytest
from starlette.testclient import TestClient

from notebook import context, db, mirror, urlfetch
from notebook.imports import Imports
from notebook.store import Notebook, NotebookError
from notebook.web.app import create_app
from notebook.workflows import Workflows
from test_imports import export, fact
from test_mcp_stdio import call, connect


@pytest.fixture
def web(nb):
    with TestClient(create_app(nb, with_mcp=False), base_url="http://127.0.0.1:8765") as client:
        yield client


# 1
def test_a_notebook_with_the_old_double_decision_opens_and_rebuilds(nb, project, tmp_path):
    iid = Imports(nb).run(export(fact("goal", "Reach readers outside")))["import_id"]
    conn = sqlite3.connect(nb.path)
    for (name,) in conn.execute("SELECT name FROM sqlite_master WHERE type='trigger'").fetchall():
        conn.execute(f"DROP TRIGGER {name}")
    for action in ("accept", "reject"):
        conn.execute("INSERT INTO review_actions(fact_id,action,actor,created_at) VALUES (?,?,'user','2026-12-01T00:00:00.000Z')",
                     (f"{iid}-0", action))
    conn.commit()
    conn.close()
    again = Notebook(nb.dir)
    again.add_entry(project, "note", "still works")
    with pytest.raises(sqlite3.IntegrityError, match="append-only"):  # the triggers came back
        with again.tx() as c:
            c.execute("DELETE FROM review_actions")
    mirror.sync_all(again)
    rebuilt = mirror.rebuild(again.dir, tmp_path / "re")
    assert Imports(rebuilt).fact(f"{iid}-0")["action"]["action"] == "accept"


def test_older_triggers_are_upgraded(nb):
    with sqlite3.connect(nb.path) as conn:
        conn.execute("DROP TRIGGER entries_no_replace")
    Notebook(nb.dir)
    with nb.read() as conn:
        assert db._existing_triggers(conn) == db._triggers()


# 2
def test_use_import_keeps_a_date_the_import_left_out(nb, project):
    e = nb.add_entry(project, "deadline", "Final presentation in room 204", date="2026-12-03", key="talk")
    imp = Imports(nb)
    iid = imp.run(export(fact("deadline", "Final presentation in room 310", key="talk")))["import_id"]
    imp.resolve(f"{iid}-0", "use_import")
    assert (nb.entry(e["entry_id"])["date"], nb.entry(e["entry_id"])["text"][-3:]) == ("2026-12-03", "310")


def test_a_deadline_cannot_lose_its_date(web, nb, project):
    e = nb.add_entry(project, "deadline", "Talk", date="2026-12-03")
    web.post(f"/e/{e['entry_id']}/edit", data={"text": "Talk", "date": "", "state": "active", "shown": "1"})
    assert nb.entry(e["entry_id"])["date"] == "2026-12-03"


# 3
@pytest.mark.parametrize("a, b", [
    ("The team chose option A for the launch plan", "The team chose option B for the launch plan"),
    ("Members opt in to the weekly newsletter", "Members opt out of the weekly newsletter"),
    ("The vote was 12 for and 3 against the change", "The vote was 3 for and 12 against the change"),
    ("Analysis scripts are written in R for the lab", "Analysis scripts are written in C for the lab"),
])
def test_small_word_contradictions_are_never_folded_away(web, nb, project, a, b):
    nb.add_entry(project, "note", a)
    imp = Imports(nb)
    iid = imp.run(export(fact("note", b)))["import_id"]
    f = imp.fact(f"{iid}-0")
    assert not f["exact"]
    assert b in web.get(f"/imports/{iid}").text.split("already in your notebook")[0]


# 4
@pytest.mark.parametrize("text, least", [
    ("The notebook stores what a project is and how you work on it, and any AI can load both. ", 0.6),
    ("Priya approves vendor invoices above $400, and Glenn handles scheduling and liability paperwork. ", 0.6),
    ("Проект хранит решения и причины, чтобы следующая сессия не начинала всё сначала. ", 0.25),
    ("このプロジェクトは決定とその理由を保存し、次のセッションが最初からやり直さないようにします。", 0.3),
    ("यह परियोजना निर्णय और उनके कारण संग्रहीत करती है ताकि अगला सत्र फिर से शुरू न हो। ", 0.25),
    ("يحفظ المشروع القرارات وأسبابها حتى لا تبدأ الجلسة التالية من جديد. ", 0.25),
    ("Mae'r prosiect yn cadw penderfyniadau a'u rhesymau fel nad yw'r sesiwn nesaf yn dechrau. ", 0.6),
    ("xqzvkj wrtplm bghfdk zzxqy mnbvc plokij qazwsx edcrfv tgbyhn ujmik ", 0.6),
])
def test_size_estimate_is_safe_but_not_wasteful(text, least):
    tiktoken = pytest.importorskip("tiktoken")
    try:
        real = len(tiktoken.get_encoding("o200k_base").encode(text * 10))
    except Exception:
        pytest.skip("tiktoken encoding not available offline")
    estimate = context.estimate_tokens(text * 10)
    assert least <= real / estimate <= 1.07


def test_a_long_english_summary_is_kept(nb):
    nb.create_project("P", "The notebook keeps the plan, the reasons behind it, and the open questions. " * 8)
    line = context.build(nb, "p")["text"].split("What it is: ")[1].split("\n")[0]
    assert len(line) > 560


# 5
STEPS = "<ol><li>First step here</li><li>Second step here</li><li>Third step here</li></ol>"


@pytest.mark.parametrize("html", [
    f"<body><nav><a>Menu</a><main><h1>T</h1>{STEPS}</main></body>",
    f"<body><div><aside>side</div><article><h1>T</h1>{STEPS}</article></body>",
    f"<body><div><form><input></div><main><h1>T</h1>{STEPS}</main></body>",
    "<main><h1>T</h1><ol><li>First step here<li>Second step here<li>Third step here",
    f"<main><h1>T</h1></ul>{STEPS}</main>",
    f"<body><h1>T</h1><svg><title>icon</title></svg>{STEPS}</body>",
    f"<article><h1>T</h1>{STEPS}</article><article><h2>Related</h2><ol>" + "<li>Ten tips for faster builds</li>" * 9 + "</ol></article>",
    "<main><ol><li>First step here<ul><li>a detail</li></ul></li><li>Second step here</li><li>Third step here</li></ol></main>",
    f"<body><nav><ol>{'<li>Menu entry number</li>' * 9}</ol></nav><header><ol>{'<li>Header entry here</li>' * 9}</ol></header>{STEPS}</body>",
])
def test_messy_pages_still_give_the_steps(html):
    steps = [s["do"] for s in urlfetch.draft_card("https://e.com/x", html)["steps"]]
    assert [s.split(" here")[0] for s in steps] == ["First step", "Second step", "Third step"]


# 6: tests the first round was missing
def test_classification_follows_an_edit_to_the_notebook(nb, project):
    e = nb.add_entry(project, "deadline", "Final talk", date="2026-12-03", key="talk")
    imp = Imports(nb)
    iid = imp.run(export(fact("deadline", "Final talk", date="2026-12-04", key="talk")))["import_id"]
    assert imp.fact(f"{iid}-0")["classification"] == "conflict"
    Notebook(nb.dir).edit_entry(e["entry_id"], date="2026-12-04")  # another process
    assert imp.fact(f"{iid}-0")["classification"] == "duplicate"


def test_nothing_can_change_between_the_look_and_the_write(nb, project):
    """The check and the choice hold one lock, so another writer waits its turn instead of slipping in between."""
    import threading

    e = nb.add_entry(project, "deadline", "Talk", date="2026-12-03", key="talk")
    imp = Imports(nb)
    iid = imp.run(export(fact("deadline", "Talk", date="2026-12-09", key="talk")))["import_id"]
    real, order, threads = imp.fact, [], []

    def other():
        Notebook(nb.dir, mirror=False).edit_entry(e["entry_id"], date="2026-12-05")
        order.append("other")

    looks = []

    def slow(fact_id):
        looks.append(fact_id)
        if len(looks) == 2:  # the first look is before the lock, the second is under it
            threads.append(threading.Thread(target=other))
            threads[0].start()
            time.sleep(0.5)
        return real(fact_id)

    imp.fact = slow
    shown = real(f"{iid}-0")["shown"]
    imp.resolve(f"{iid}-0", "use_date", shown=shown)
    order.append("resolve")
    threads[0].join(10)
    history = [(h["version"], h["date"]) for h in nb.entry_history(e["entry_id"])]
    assert history == [(1, "2026-12-03"), (2, "2026-12-09"), (3, "2026-12-05")]


def test_repeat_page_views_do_not_classify_again(nb, project, monkeypatch):
    import notebook.imports as module

    for i in range(20):
        nb.add_entry(project, "note", f"Entry about thing {i}")
    imp = Imports(nb)
    iid = imp.run(export(*[fact("note", f"Claim about item {i}") for i in range(10)]))["import_id"]
    imp.facts(iid)
    calls = []
    original = module.classify
    monkeypatch.setattr(module, "classify", lambda *a: calls.append(1) or original(*a))
    imp.facts(iid)
    assert calls == []


# 7
def test_adding_many_clean_facts_is_quick(nb, project):
    nb.mirror_enabled = False
    words = "amber birch cedar dune ember fern grove hazel iris jade kelp lilac maple north".split()
    for i in range(400):
        nb.add_entry(project, "note", f"{words[i % 14]} {words[(i * 3 + 1) % 14]} {words[(i * 5 + 2) % 14]} ledger line")
    imp = Imports(nb)
    rng = random.Random(7)  # made-up words, so no two claims are alike
    texts = [" ".join("".join(rng.choice("abcdefghijklmnoprstuvw") for _ in range(7)) for _ in range(4)) for _ in range(60)]
    iid = imp.run(export(*[fact("goal", t) for t in texts]))["import_id"]
    start = time.time()
    assert imp.accept_clean(iid) == 60
    assert time.time() - start < 8


# 10
def test_near_misses_stay_on_review_after_the_last_waiting_fact(web, nb, project):
    nb.add_entry(project, "note", "Door-to-door flyers brought in far more signups than social media posts")
    imp = Imports(nb)
    iid = imp.run(export(fact("note", "Social media posts brought in far more signups than door-to-door flyers"),
                         fact("goal", "Reach readers outside")))["import_id"]
    labels = [f["classification"] for f in imp.facts(iid)]
    assert labels == ["duplicate", "new"]
    imp.resolve(f"{iid}-1", "reject")
    page = web.get("/review").text
    assert "Which wording should stay?" in page and "Nothing to review" not in page
    imp.resolve(f"{iid}-0", "keep_both")
    assert "Nothing to review" in web.get("/review").text


# 11
def test_replace_through_the_hidden_row_number_is_refused(nb, project):
    Imports(nb).run(export(fact("goal", "g one")))
    conn = sqlite3.connect(nb.path)
    for table in ("imports", "projects", "import_facts"):
        row = conn.execute(f"SELECT * FROM {table} LIMIT 1").fetchone()
        cols = [c[1] for c in conn.execute(f"PRAGMA table_info({table})")]
        with pytest.raises(sqlite3.IntegrityError, match="append-only"):
            conn.execute(f"INSERT OR REPLACE INTO {table}(rowid,{','.join(cols)}) VALUES (1,{','.join('?' * len(row))})",
                         ("evil", *row[1:]))


# 12
def test_comment_markers_cannot_be_assembled(nb):
    assert "<!--" not in nb.create_project("A <!<!---- x -<!---->-> y")["name"]


async def test_a_client_cannot_call_itself_the_app(nb, project):
    card = dict(name="Flow", purpose="p", when_to_use="w", steps=["s"])
    async with connect(nb, name="app") as c:
        saved = await call(c, "save_workflow", card=card)
        e = await call(c, "add_entry", project=project, kind="note", text="x")
    assert e["via"] == "mcp:app" and Workflows(nb).get(saved["id"])["via"] == "mcp:app"
