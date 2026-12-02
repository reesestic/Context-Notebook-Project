import io
import json
import time
import zipfile

import pytest
from starlette.testclient import TestClient

from notebook import bulk, mirror
from notebook.imports import Imports
from notebook.store import NotebookError
from notebook.web.app import create_app


def fact(kind="note", text="The app has a map", **over):
    base = dict(kind=kind, text=text, confidence="high", evidence={"type": "user_said", "detail": "said in chat"})
    return {k: v for k, v in {**base, **over}.items() if v is not None}


def reply(*projects, ai="chatgpt", **extra):
    return {"schema_version": "1.0", "ai": ai, "projects": [{"name": n, "facts": list(f)} for n, f in projects], **extra}


def names(found):
    return [p["name"] for p in found.projects]


@pytest.fixture
def web(nb):
    return TestClient(create_app(nb, with_mcp=False), base_url="http://127.0.0.1:8765", follow_redirects=True)


# -- reading a reply ----------------------------------------------------------


def test_reply_with_chat_and_fences_around_it():
    text = "Sure!\n```json\n" + json.dumps(reply(("Alpha", [fact()]), ("Beta", [fact(text="Two")]))) + "\n```\nWant more?"
    found = bulk.read_reply(text, "other")
    assert names(found) == ["Alpha", "Beta"] and found.ai == "chatgpt" and not found.problems and not found.cut_off


def test_several_replies_pasted_together_are_one_list():
    a, b = reply(("Alpha", [fact()]), not_included=["Beta", "Gamma"]), reply(("beta", [fact(text="Two")]))
    found = bulk.read_reply(json.dumps(a) + "\n\nNow the rest:\n" + json.dumps(b), "other")
    assert names(found) == ["Alpha", "beta"] and found.left_out == ["Gamma"]


def test_the_single_project_format_works_too():
    one = {"schema_version": "1.0", "ai": "gemini", "project": "Alpha", "facts": [fact()]}
    found = bulk.read_reply(json.dumps(one) + json.dumps({**one, "project": "Beta"}), "other")
    assert names(found) == ["Alpha", "Beta"] and found.ai == "gemini"


@pytest.mark.parametrize("cut", [0.45, 0.6, 0.75, 0.9, 0.99])
def test_a_reply_cut_off_anywhere_keeps_every_whole_project(cut):
    full = json.dumps(reply(*[(f"Project {n}", [fact(text=f"Fact {m} of {n}") for m in range(4)]) for n in range(6)]))
    part = full[: int(len(full) * cut)]
    found = bulk.read_reply(part, "other")
    whole = part.count('"}}]}')  # a project that was closed
    assert found.cut_off and len(found.projects) == whole and all(len(p["facts"]) == 4 for p in found.projects)


def test_a_cut_off_project_is_named_and_the_next_reply_fills_it_in():
    first = json.dumps(reply(("Alpha", [fact()]), ("Beta", [fact(text="Two"), fact(text="Three")])))
    cut = first[: first.index("Three")]
    found = bulk.read_reply(cut, "other")
    assert names(found) == ["Alpha"] and found.left_out == ["Beta"]
    found = bulk.read_reply(cut + "\n" + json.dumps(reply(("Beta", [fact(text="Two"), fact(text="Three")]))), "other")
    assert names(found) == ["Alpha", "Beta"] and found.left_out == [] and len(found.projects[1]["facts"]) == 2


def test_trailing_commas():
    assert names(bulk.read_reply('{"ai":"claude","projects":[{"name":"Alpha","facts":[{"kind":"note","text":"x","confidence":"high",},],},],}', "other")) == ["Alpha"]


@pytest.mark.parametrize("text", ["", "   ", "hello", "{}", '{"a": 1}', "[1, 2]", '{"a":' * 3000, "{" * 5000, '{"projects": "x"}'])
def test_nothing_usable_is_refused(text):
    with pytest.raises(NotebookError):
        bulk.read_reply(text, "other")


def test_deep_nesting_is_fast():
    start = time.time()
    with pytest.raises(NotebookError):
        bulk.read_reply('{"projects":[' * 100000, "other")
    assert time.time() - start < 5


@pytest.mark.parametrize("raw, want", [
    (dict(text="x"), dict(kind="note", confidence="low")),
    (dict(kind="DECISION", text="x", confidence="High"), dict(kind="decision", confidence="high")),
    (dict(kind="milestone", text="x", confidence="certain"), dict(kind="note", confidence="low")),
    (dict(text="Ships", date="spring 2027", confidence="high"), dict(text="Ships (spring 2027)")),
    (dict(text="Ships", date="2026-12-03T14:00:00Z", confidence="high"), dict(date="2026-12-03T14:00")),
    (dict(text="Ships", date="2026-13-40", confidence="high"), dict(text="Ships (2026-13-40)")),
    (dict(text="x", evidence="my notes", confidence="high"), dict(evidence={"type": "unknown", "detail": "my notes"})),
    (dict(text="x", evidence={"type": "vibes"}, confidence="high"), dict(evidence={"type": "unknown"})),
    (dict(text="x", key="k" * 200, sql="drop", confidence="high"), dict(text="x")),
])
def test_repairs_only_weaken(raw, want):
    got = bulk._fact(raw)
    assert want.items() <= got.items() and "sql" not in got


@pytest.mark.parametrize("raw", [None, 3, "x", {}, {"text": 5}, {"text": "  "}, {"text": "x" * 2001}, {"text": "\x00"}])
def test_unusable_claims_are_dropped_and_counted(raw):
    found = bulk.read_reply(json.dumps({"projects": [{"name": "Alpha", "facts": [fact(), raw]}]}), "claude")
    assert len(found.projects[0]["facts"]) == 1 and "1 claim could not be used" in found.problems[0] and found.ai == "claude"


def test_what_is_read_always_passes_the_strict_check(nb):
    odd = [dict(text=t, date=d, kind=k, evidence=e, confidence=c, key=x, why=x) for t in ("a", "é" * 1990)
           for d in (None, "soon", "2026-12-03") for k in ("note", "??") for e in (None, "s", {"type": "document"}, [])
           for c in ("high", None) for x in (None, "", "#", "<!--")]
    found = bulk.read_reply(json.dumps({"projects": [{"name": "Alpha", "facts": odd[i:i + 40]} for i in range(0, len(odd), 40)]}), "other")
    r = bulk.apply(nb, Imports(nb), found, [(0, "", "Alpha")])
    assert r["failed"] == [] and len(r["imports"]) == 1


def test_bad_names_and_empty_projects():
    found = bulk.read_reply(json.dumps(reply(("", [fact()]), ("!!!", [fact()]), ("Empty", []), ("<!-- x -->Real", [fact()]))), "other")
    assert names(found) == ["x Real"] or names(found) == ["xReal"]
    assert any("Empty" in p for p in found.problems) and any("no usable name" in p for p in found.problems)


def test_limits():
    found = bulk.read_reply(json.dumps(reply(*[(f"P{n}", [fact()]) for n in range(130)])), "other")
    assert len(found.projects) == 100 and any("130" in p for p in found.problems)
    found = bulk.read_reply(json.dumps(reply(("Big", [fact(text=f"fact {n}") for n in range(250)]))), "other")
    assert len(found.projects[0]["facts"]) == 200 and "50 claims" in found.problems[0]


# -- Claude's export ----------------------------------------------------------------

PROJECTS = [
    {"uuid": "u1", "name": "Thesis", "description": "My thesis on tide pools.", "prompt_template": "Always cite sources.\n\nKeep it short.",
     "is_starter_project": False, "docs": [{"uuid": "d", "filename": "outline.md", "content": "SECRET CONTENT"}]},
    {"uuid": "u2", "name": "Band site", "description": "", "prompt_template": "", "docs": []},
    {"uuid": "u3", "name": "How to use Claude", "description": "x", "prompt_template": "", "is_starter_project": True, "docs": []},
]
MEMORIES = [{"conversations_memory": "PRIVATE GENERAL MEMORY", "account_uuid": "a", "project_memories": {
    "u1": "**Purpose & context**\n\nThe thesis studies tide pools. Dr. Lee advises it, e.g. on methods. It started in May.\n\n"
          "**Current state**\n\nChapter 2 is drafted. Chapter 3 is open.\n\n**On the horizon**\n\n- Defend in April 2027\n- Submit to a journal\n\n"
          "**Key learnings & principles**\n\nSmall samples mislead.\n",
    "gone": "orphan"}}]


def export(**files):
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as zf:
        for name, data in files.items():
            zf.writestr(name.replace("__", "/") + ".json", data if isinstance(data, (str, bytes)) else json.dumps(data))
    buf.seek(0)
    return buf


def read_zip(**files):
    return bulk.read([("data.zip", export(**files))], "", "claude")


def test_claude_export():
    found = read_zip(projects=PROJECTS, memories=MEMORIES, conversations=[{"chat_messages": [{"text": "PRIVATE CHAT"}]}], users=[{"email_address": "a@b.c"}])
    assert found.ai == "claude" and names(found) == ["Thesis"]
    facts = found.projects[0]["facts"]
    by = {}
    for f in facts:
        by.setdefault(f["kind"], []).append(f["text"])
    assert by["summary"] == ["My thesis on tide pools."] and by["status"] == ["Chapter 2 is drafted."]
    assert by["goal"] == ["Defend in April 2027", "Submit to a journal"] and by["lesson"] == ["Small samples mislead."]
    assert "Dr. Lee advises it, e.g. on methods." in by["note"] and "Always cite sources.\n\nKeep it short." in by["note"]
    assert any("outline.md" in t for t in by["note"]) and "Chapter 3 is open." in by["note"]
    text = json.dumps(found.projects)
    assert not any(s in text for s in ("SECRET CONTENT", "PRIVATE", "a@b.c", "How to use"))
    assert any("Band site" in p for p in found.problems) and any("1 project that the export does not name" in p for p in found.problems)


def test_claude_export_in_a_subfolder_and_as_loose_files():
    assert names(read_zip(**{"batch__projects": PROJECTS, "batch__memories": MEMORIES})) == ["Thesis"]
    files = [("projects.json", io.BytesIO(json.dumps(PROJECTS).encode())), ("memories.json", io.BytesIO(json.dumps(MEMORIES).encode()))]
    assert names(bulk.read(files, "", "claude")) == ["Thesis"]
    assert names(read_zip(projects__a=PROJECTS[0], memories=MEMORIES)) == ["Thesis"]


def test_claude_export_without_memory_says_so():
    found = read_zip(projects=PROJECTS)
    assert names(found) == ["Thesis"] and any("no project memory" in p for p in found.problems)


def test_unknown_memory_form_is_skipped_not_guessed():
    found = read_zip(projects=PROJECTS, memories={"files": []})
    assert names(found) == ["Thesis"] and any("does not know" in p for p in found.problems)


@pytest.mark.parametrize("files, message", [
    (dict(conversations=[{"mapping": {}, "title": "x"}], user={}), "Use the prompt"),
    (dict(hello={}), "no projects.json"),
    (dict(projects=[]), "no projects in it"),
    (dict(projects="{not json"), "not readable"),
    (dict(memories=MEMORIES), "project names"),
])
def test_other_zips_are_refused_with_a_reason(files, message):
    with pytest.raises(NotebookError, match=message):
        read_zip(**files)


def test_broken_zip_and_chat_file():
    blob = export(projects=PROJECTS).getvalue()
    with pytest.raises(NotebookError):
        bulk.read([("x.zip", io.BytesIO(blob[: len(blob) // 2]))], "", "claude")
    with pytest.raises(NotebookError, match="chats"):
        bulk.read([("conversations.json", io.BytesIO(json.dumps([{"mapping": {}}]).encode()))], "", "chatgpt")


def test_zip_bomb_member_is_not_unpacked(monkeypatch):
    monkeypatch.setattr(bulk, "MAX_MEMBER", 10_000)
    found = read_zip(projects=PROJECTS, memories=b" " * 50_000_000)
    assert names(found) == ["Thesis"] and any("larger than" in p for p in found.problems)


def test_reply_and_export_together():
    found = bulk.read([("data.zip", export(projects=PROJECTS, memories=MEMORIES))], json.dumps(reply(("Thesis", [fact(text="Extra")]), ("New", [fact()]))), "claude")
    assert names(found) == ["Thesis", "New"] and any(f["text"] == "Extra" for f in found.projects[0]["facts"]) and len(found.projects[0]["facts"]) > 5


# -- choosing ------------------------------------------------------------------------


@pytest.mark.parametrize("name, want", [
    ("Demo Project", ("demo-project", True)), ("demo project", ("demo-project", True)), ("Demo Projects", ("demo-project", False)),
    ("Demo Project for class", ("demo-project", False)), ("Garden", ("", False)), ("Project", ("", False)),
])
def test_suggestion(nb, project, name, want):
    assert bulk.suggest(name, nb.projects()) == want


def test_apply_makes_projects_and_waits_for_review(nb, project):
    nb.add_entry(project, "deadline", "Final talk", date="2026-12-03", key="talk date")
    imp = Imports(nb)
    found = bulk.read_reply(json.dumps(reply(("Demo Project", [fact("deadline", "Final talk", date="2026-12-04", key="talk date")]),
                                             ("Garden", [fact(text="Plant 40 bulbs with Dana Reyes")]), ("Skipped", [fact(text="never")]))), "other")
    r = bulk.apply(nb, imp, found, [(0, "demo-project", "Demo Project"), (1, "", "Garden plan")])
    assert r["created"] == ["garden-plan"] and len(r["imports"]) == 2 and not r["failed"]
    assert imp.facts(r["imports"][0])[0]["classification"] == "conflict"
    assert imp.facts(r["imports"][1])[0]["clean"]  # nothing to compare with, so no 'never seen this number' warning
    assert nb.entries("garden-plan") == [] and {p["id"] for p in nb.projects()} == {"demo-project", "garden-plan"}
    again = bulk.apply(nb, imp, found, [(0, "demo-project", ""), (1, "garden-plan", "")])
    assert again["already"] == ["Demo Project", "Garden"] and not again["imports"]


def test_a_failure_in_one_project_does_not_stop_the_rest(nb):
    found = bulk.read_reply(json.dumps(reply(("A", [fact()]), ("B", [fact()]))), "other")
    r = bulk.apply(nb, Imports(nb), found, [(0, "no-such", "A"), (1, "", "B")])
    assert len(r["failed"]) == 1 and r["created"] == ["b"]


def test_claims_from_one_export_do_not_vouch_for_each_other(nb, project):
    nb.add_entry(project, "note", "We meet on Tuesdays")
    imp = Imports(nb)
    r = imp.run({"schema_version": "1.0", "ai": "chatgpt", "project": "Demo Project", "facts": [
        fact(text="The budget is 9100 dollars"), fact(text="Out of 9100 the travel share is small")]})
    a, b = imp.facts(r["import_id"])
    assert a["flags"] and b["flags"]
    imp.resolve(a["id"], "accept")
    assert "a number the notebook has not seen" in imp.fact(b["id"])["flags"]


def import_one(nb, name, *facts):
    imp = Imports(nb)
    found = bulk.read_reply(json.dumps(reply((name, list(facts)))), "other")
    return imp, bulk.apply(nb, imp, found, [(0, "", name)])["imports"][0]


def test_a_contradiction_inside_one_reply_is_held_before_anything_is_added(nb):
    imp, i = import_one(nb, "A", fact("deadline", "Final talk", date="2026-12-03", key="talk date"),
                        fact("deadline", "Final talk", date="2026-12-05", key="talk date"), fact(text="The hall is green"))
    a, b, c = imp.facts(i)
    assert not a["fine"] and not b["fine"] and c["fine"]  # neither date goes in with the rest
    assert b["rival"]["id"] == a["id"] and b["matched"] is None and a["contested"]
    assert imp.counts(i) | {"clean": 1, "needs_you": 1, "waiting": 2} == imp.counts(i)  # one card for the two
    assert imp.accept_clean(i) == 1 and imp.counts(i)["waiting"] == 1


@pytest.mark.parametrize("keep, left", [("this", ["2026-12-05"]), ("other", ["2026-12-03"]), ("neither", [])])
def test_picking_between_two_claims_of_one_reply(nb, keep, left):
    imp, i = import_one(nb, "A", fact("deadline", "Final talk", date="2026-12-03", key="talk date"),
                        fact("deadline", "Final talk", date="2026-12-05", key="talk date"))
    b = imp.facts(i)[1]
    with pytest.raises(NotebookError, match="pick one"):
        imp.resolve(b["id"], "accept")
    with pytest.raises(NotebookError, match="changed after"):
        imp.pick(b["id"], keep, shown="e_1@1")
    imp.pick(b["id"], keep, shown=b["shown"])
    assert [e["date"] for e in nb.entries("a", kind="deadline")] == left and imp.counts(i)["waiting"] == 0
    with pytest.raises(NotebookError, match="already decided"):
        imp.pick(b["id"], keep)


def test_a_claim_that_disputes_another_waiting_import_is_held(nb):
    imp, project = Imports(nb), nb.create_project("Party")["id"]
    for ai, day in (("chatgpt", "18"), ("gemini", "25")):
        imp.run({"schema_version": "1.0", "ai": ai, "project": project, "facts": [fact("deadline", "Launch party", date=f"2099-01-{day}"), fact(text={"chatgpt": "Invitations go out by mail", "gemini": "The band wears green hats"}[ai])]})
    first, second = sorted(imp.imports(project), key=lambda r: r["created_at"])
    assert imp.counts(first["id"])["clean"] == 1 and imp.counts(second["id"])["clean"] == 1  # neither date is in "Looks fine"
    held = imp.facts(second["id"])[0]
    assert held["rival"]["date"] == "2099-01-18" and held["rival"]["ai"] == "chatgpt" and not held["fine"]
    assert len(imp.queue(project)) == 3 and imp.counts(first["id"])["waiting"] == 2  # one card, and neither import says it is done
    assert sum(imp.accept_clean(i["id"]) for i in (first, second)) == 2


def test_two_statuses_in_one_reply_are_not_a_conflict(nb):
    imp, i = import_one(nb, "Grad school", fact("status", "The second statement draft is finished."), fact("status", "A third recommendation letter is still needed."))
    assert [f["fine"] for f in imp.facts(i)] == [True, True] and imp.accept_clean(i) == 2
    assert [(e["kind"], e["text"], e["version"]) for e in nb.entries("grad-school")] == [
        ("status", "The second statement draft is finished.", 1), ("note", "A third recommendation letter is still needed.", 1)]


def test_one_at_a_time_gives_the_same_result(nb):
    imp, i = import_one(nb, "Grad school", fact("status", "The second draft is finished."), fact("status", "A third letter is still needed."))
    for f in imp.facts(i):
        imp.resolve(f["id"], "accept", shown=f["shown"])
    assert [e["kind"] for e in nb.entries("grad-school")] == ["status", "note"]


def test_two_statuses_still_conflict_with_one_the_notebook_already_has(nb, project):
    nb.add_entry(project, "status", "The lease is signed")
    imp = Imports(nb)
    r = imp.run({"schema_version": "1.0", "ai": "chatgpt", "project": project, "facts": [
        fact("status", "Volunteers are being trained"), fact("status", "The lease has not been signed yet")]})
    assert [f["classification"] for f in imp.facts(r["import_id"])] == ["conflict", "conflict"] and imp.accept_clean(r["import_id"]) == 0


def test_statuses_that_give_different_numbers_are_held(nb):
    imp, i = import_one(nb, "Map", fact("status", "7 of the 20 coffee spots are done"), fact("status", "12 of the 20 coffee spots are done"))
    assert [(f["fine"], f["contested"]) for f in imp.facts(i)] == [(False, True), (False, False)]


def test_the_same_thing_said_twice_is_kept_once(nb):
    imp, i = import_one(nb, "Map", fact(text="The hall is green"), fact(text="the hall is green."), fact("event", "Painted it"))
    assert [(f["fine"], f["open"]) for f in imp.facts(i)] == [(True, True), (False, False), (True, True)]
    assert imp.accept_clean(i) == 2 and imp.counts(i)["waiting"] == 0


def one(nb, project, f):
    imp = Imports(nb)
    r = imp.run({"schema_version": "1.0", "ai": "chatgpt", "project": project, "facts": [f]})
    return imp.facts(r["import_id"])[0]


def test_the_projects_own_name_is_not_a_warning_or_a_likeness(nb):
    nb.create_project("CS 598 Final Project")
    nb.add_entry("cs-598-final-project", "note", "The CS 598 final project meets on Tuesdays")
    f = one(nb, "CS 598 Final Project", fact(text="The CS 598 final project uses purple slides"))
    assert f["flags"] == [] and f["classification"] == "new" and f["clean"]
    f = one(nb, "CS 598 Final Project", fact(text="The CS 598 final project's budget is 900 dollars"))
    assert f["flags"] == ["a number the notebook has not seen"]


def test_an_export_cannot_name_itself_to_hide_a_difference(nb, project):
    nb.add_entry(project, "note", "The survey had 40 responses in the spring")
    imp = Imports(nb)
    r = imp.run({"schema_version": "1.0", "ai": "claude", "project": "55 responses", "facts": [fact(text="The survey had 55 responses in the spring")]}, project=project)
    assert imp.facts(r["import_id"])[0]["classification"] == "conflict"


@pytest.mark.parametrize("kind, text, date, want", [
    ("deadline", "The talk happens in the big hall", "2099-12-04", "conflict"),        # same occasion, other day
    ("event", "The talk happens in the big hall", "2099-12-04T14:00", "conflict"),
    ("event", "Something unrelated at that hour", "2099-12-04T14:00", "conflict"),     # same hour, one day apart
    ("event", "Class meets", "2099-12-10T14:00", "near"),
    ("deadline", "The talk is on December 17", "2099-12-17", "near"),
    ("event", "The talk is on December 4, 2099 at 2 PM", None, "conflict"),            # the date is only in the words
    ("deadline", "The talk is on 12/4/2099", None, "conflict"),
    ("note", "The talk moved to December 4, 2099", None, "near"),                      # words, not a date slot: held beside it
    ("deadline", "Hand in the poster", "2099-12-04", "near"),                          # close, but maybe another thing
    ("deadline", "Hand in the poster", "2099-12-03", "near"),                          # the same day, no shared subject
    ("deadline", "The talk", "2099-12-03", "conflict"),                                # the same day and subject
    ("event", "We show everything in room 1404", "2099-12-03T14:00", "conflict"),      # the same day and hour
    ("event", "Guests arrive", "2099-12-03", "near"),
    ("event", "Rehearse the talk out loud", "2099-12-02", "near"),                     # a rehearsal is not the talk
    ("event", "Practice talk", "2099-12-03T10:00", "near"),
    ("event", "Lab report", "2099-12-03T23:59", "near"),                               # 23:59 only means 'that day'
    ("deadline", "Hand in the poster", "2099-12-20", "flag"),                          # a date nobody has seen
    ("event", "Guests arrive", "2099-06-01", "clean"),
    ("note", "The printer is closed", "2099-12-04", "clean"),
    ("note", "Dana is away on December 3, 2099", None, "clean"),
    ("goal", "Finish the poster", "2099-12-03", "clean"),                              # agrees, adds no second date
    ("event", "The talk was practiced", "2020-12-04", "clean"),                        # in the past
])
def test_a_second_date_for_one_occasion_is_never_one_click_away(nb, project, kind, text, date, want):
    nb.add_entry(project, "deadline", "Final presentation with a live demo", date="2099-12-03T14:00")
    f = one(nb, "Demo Project", fact(kind, text, date=date))
    got = "conflict" if f["classification"] == "conflict" else "near" if f["near"] else "flag" if f["flags"] else "clean"
    assert got == want, (f["reason"], f["flags"])
    if want in ("conflict", "near"):
        assert (f["matched"] or f["near"])["text"].startswith("Final presentation") and not f["fine"]


def test_two_named_things_on_one_day_can_both_stay(nb, project):
    nb.add_entry(project, "deadline", "The application to Illinois is due", date="2099-12-15")
    f = one(nb, "Demo Project", fact("deadline", "The application to Michigan is due", date="2099-12-15"))
    assert f["classification"] != "duplicate" and not f["fine"]


def test_the_two_dates_from_the_stress_test(tmp_path, monkeypatch):
    from notebook import demo, imports
    from notebook.store import Notebook

    monkeypatch.setattr(imports, "today", lambda: "2026-12-01")  # the demo's dates pass, the test should not
    demo.reset(tmp_path / "d")
    nb = Notebook(tmp_path / "d")
    imp = Imports(nb)
    found = bulk.read_reply((demo.ROOT / "demo" / "imports" / "all_projects.json").read_text(), "chatgpt")
    picks = [(n, bulk.suggest(p["name"], nb.projects())[0], p["name"]) for n, p in enumerate(found.projects)]
    ids = bulk.apply(nb, imp, found, picks)["imports"]
    counts = [imp.counts(i) for i in ids]
    assert sum(c["facts"] for c in counts) == 29 == sum(c["waiting"] for c in counts)
    assert sum(c["clean"] for c in counts) == 21 == sum(imp.accept_clean(i) for i in ids)
    assert len(imp.queue()) == 8
    for pid in ("cs-598-final-project", "campus-coffee-map"):
        days = [e["date"][:10] for e in nb.entries(pid) if e["kind"] in ("deadline", "event") and e["date"] and e["date"] > "2026-12-01"]
        assert len(days) == len(set(days)) and "2026-12-04" not in days
    assert [e["kind"] for e in nb.entries("grad-school-applications")].count("status") == 1


def test_past_events_near_a_deadline_are_fine(nb, project):
    nb.add_entry(project, "deadline", "Final presentation", date="2020-12-03")
    assert one(nb, "Demo Project", fact("event", "Painted the big hall", date="2020-12-02"))["clean"]


def test_two_things_from_one_list_are_not_a_contradiction(nb):
    imp = Imports(nb)
    nb.create_project("Grad school")
    r = imp.run({"schema_version": "1.0", "ai": "claude", "project": "Grad school", "facts": [
        fact("deadline", "The Illinois application is due on December 15, 2026.", date="2026-12-15"),
        fact("deadline", "The Michigan application is due on January 5, 2027.", date="2027-01-05")]})
    assert imp.accept_clean(r["import_id"]) == 2


def test_but_the_same_subject_twice_still_is(nb):
    imp = Imports(nb)
    nb.create_project("Grad school")
    r = imp.run({"schema_version": "1.0", "ai": "claude", "project": "Grad school", "facts": [
        fact("deadline", "The Illinois application is due on December 15, 2026.", date="2026-12-15"),
        fact("deadline", "The Illinois application is due on January 5, 2027.", date="2027-01-05")]})
    assert imp.accept_clean(r["import_id"]) == 0 and imp.counts(r["import_id"])["waiting"] == 1


# -- nothing a page says is taken on trust -----------------------------------


@pytest.mark.parametrize("mine, theirs", [
    (("deadline", "The application to Illinois is due", "2099-12-15"), ("deadline", "The application to Michigan is due", "2099-12-15")),
    (("deadline", "Homework 3 is due", "2099-12-10"), ("deadline", "Homework 4 is due", "2099-12-17")),
])
def test_two_numbered_or_named_things_are_not_an_either_or(nb, project, mine, theirs):
    nb.add_entry(project, mine[0], mine[1], date=mine[2])
    f = one(nb, "Demo Project", fact(theirs[0], theirs[1], date=theirs[2]))
    assert f["classification"] == "new" and f["near"] and not f["fine"]


def test_using_their_wording_never_leaves_two_dates_in_one_entry(nb, project):
    e = nb.add_entry(project, "deadline", "The final presentation with a live demo", date="2099-12-03T14:00")
    imp = Imports(nb)
    for action, text in (("use_import", "The final presentation with a live demo is on December 4"), ("use_date", "The final presentation with a live demo is on December 5")):
        r = imp.run({"schema_version": "1.0", "ai": "chatgpt", "project": project, "facts": [fact("deadline", text)]})
        f = imp.facts(r["import_id"])[0]
        assert f["classification"] == "conflict" and f["their_date"][:10] == f"2099-12-0{text[-1]}"
        imp.resolve(f["id"], action, shown=f["shown"])
        assert nb.entry(e["entry_id"])["date"].startswith(f"2099-12-0{text[-1]}")


def test_picking_another_kind_takes_yours_out_whole_and_rewrites_nothing(web, nb, project):
    e = nb.record_decision(project, "Store data in SQLite for the notebook", "One file to copy")
    imp = Imports(nb)
    r = imp.run({"schema_version": "1.0", "ai": "chatgpt", "project": project, "facts": [fact("note", "Store data in Postgres for the notebook, not SQLite")]})
    f = imp.facts(r["import_id"])[0]
    assert f["classification"] == "conflict" and f["matched"]["entry_id"] == e["entry_id"]
    page = web.get(f"/imports/{r['import_id']}").text
    assert 'value="keep_notebook"' in page and 'value="use_import"' in page and 'value="keep_both"' not in page and "Replaces your reason" in page
    imp.resolve(f["id"], "use_import", shown=f["shown"])
    old = nb.entry(e["entry_id"])
    assert (old["state"], old["text"], old["why"]) == ("retracted", "Store data in SQLite for the notebook", "One file to copy")
    assert [x["text"] for x in nb.entries(project, kind="note")] == ["Store data in Postgres for the notebook, not SQLite"]
    assert nb.entries(project, kind="decision") == []


def test_an_entry_the_user_edited_is_no_longer_the_replys(nb):
    imp, i = import_one(nb, "A", fact("deadline", "Final talk", date="2099-12-03"), fact("status", "Drafting"))
    imp.accept_clean(i)
    talk, status = nb.entries("a", kind="deadline")[0], nb.entries("a", kind="status")[0]
    nb.edit_entry(talk["entry_id"], date="2099-12-10")
    nb.edit_entry(status["entry_id"], text="Finished")
    r = imp.run({"schema_version": "1.0", "ai": "chatgpt", "project": "A", "facts": [fact("deadline", "Final talk", date="2099-12-11"), fact("status", "Still drafting")]})
    assert [f["classification"] for f in imp.facts(r["import_id"])] == ["conflict", "conflict"] and nb.entry(status["entry_id"])["text"] == "Finished"


def test_only_a_true_repeat_is_folded_away(nb, project):
    nb.record_decision(project, "Store data in SQLite", "One file to copy")
    nb.add_entry(project, "note", "Keep the sample at 5 degrees")
    for f, same in ((fact("decision", "store data in  SQLite.", why="one file to copy"), True), (fact("decision", "Store data in SQLite"), True),
                    (fact("decision", "Store data in SQLite", why="The professor required it"), False), (fact("note", "Keep the sample at -5 degrees"), False)):
        assert one(nb, "Demo Project", f)["exact"] is same, f


def test_the_entry_beside_a_claim_has_to_be_the_one_shown(web, nb, project):
    e = nb.add_entry(project, "deadline", "Final presentation", date="2099-12-03")
    imp = Imports(nb)
    r = imp.run({"schema_version": "1.0", "ai": "chatgpt", "project": project, "facts": [fact("deadline", "Hand in the poster", date="2099-12-04")]})
    f = imp.facts(r["import_id"])[0]
    assert f["near"] and f["shown"] == f"{e['entry_id']}@1"
    nb.edit_entry(e["entry_id"], date="2099-12-06")
    assert "changed after this page was loaded" in web.post(f"/review/{f['id']}", data={"action": "accept", "shown": f["shown"]}).text
    assert len(nb.entries(project, kind="deadline")) == 1


def test_fractions_are_not_dates(nb, project):
    nb.add_entry(project, "note", "3/4 of the spots are done")
    assert one(nb, "Demo Project", fact(text="About 9/10 of users liked the map"))["classification"] == "new"


def test_follow_up_prompt(web):
    page = web.get("/import/all", params={"ai": "claude", "more": "Boat 100%41 & <oar>"})
    assert "Now these, in the same JSON shape and with the same rules: Boat 100%41 &amp; &lt;oar&gt;" in page.text


# -- the pages ---------------------------------------------------------------------------


def test_the_whole_way_through(web, nb, project):
    assert "Copy the prompt" in web.get("/import/all").text
    assert "Claude export" in web.get("/import/all?ai=claude").text
    body = json.dumps(reply(("Demo Project", [fact(text="One")]), ("Garden", [fact(text="Two")]), ("Secret", [fact(text="hush hush")]),
                            ("Band", [fact(text="Three"), fact(text="Maybe", confidence="low")]), not_included=["Boat & oar"]))
    page = web.post("/import/all", data={"ai": "chatgpt", "json": body})
    sid = page.url.path.rsplit("/", 1)[1]
    assert "4 projects from ChatGPT" in page.text and "Boat &amp; oar" in page.text and "Boat%20%26%20oar" in page.text
    assert {p["id"] for p in nb.projects()} == {"demo-project"} and Imports(nb).imports() == []
    done = web.post(f"/import/all/{sid}", data={"pick_0": "1", "target_0": "demo-project", "pick_1": "1", "name_1": "Garden", "pick_3": "1", "name_3": "The band"})
    assert done.url.path == "/review" and "3 projects, 2 new. Now pick what to add." in done.text and "Add all 3" in done.text and 'class="count">4<' in done.text
    assert not any(b"hush" in f.read_bytes() for f in nb.dir.rglob("*") if f.is_file())
    again = web.post(f"/import/all/{sid}", data={"pick_0": "1"})  # a second click
    assert again.url.path == "/review" and "already imported these" in again.text and len(Imports(nb).imports()) == 3
    assert web.get(f"/import/all/{sid}").url.path == "/review"  # and the back button
    ids = " ".join(f["id"] for i in Imports(nb).imports() for f in Imports(nb).facts(i["id"]) if f["clean"])
    assert "Added 3 to 3 projects." in web.post("/review/accept-ready", data={"facts": ids}).text
    assert "Nothing was chosen" in web.post("/review/accept-ready", data={"facts": ""}).text
    assert [e["text"] for e in nb.entries("the-band")] == ["Three"] and "already did those" in web.post("/review/accept-ready", data={"facts": ids}).text
    assert 'aria-current="true">ChatGPT' in web.get("/import/all").text


def test_the_main_ai_is_remembered(web, nb):
    web.post("/import/all", data={"ai": "gemini", "json": json.dumps(reply(("A", [fact()])))})
    assert 'aria-current="true">Gemini' in web.get("/import/all").text


def test_accept_ready_adds_only_what_the_page_listed(web, nb):
    i = bulk.apply(nb, Imports(nb), bulk.read_reply(json.dumps(reply(("A", [fact(text="One"), fact(text="Two thing")]))), "other"), [(0, "", "A")])["imports"][0]
    web.post("/review/accept-ready", data={"facts": f"{i}-1 i_nope-0 junk"})
    web.post("/review/accept-ready", data={"facts": f"{i}-1"})
    assert [e["text"] for e in nb.entries("a")] == ["Two thing"]


def test_upload_and_errors(web, nb):
    page = web.post("/import/all", data={"ai": "claude"}, files={"file": ("data.zip", export(projects=PROJECTS, memories=MEMORIES), "application/zip")})
    assert "1 project from Claude" in page.text and "Thesis" in page.text
    bad = web.post("/import/all", data={"ai": "claude", "json": "nope <b>"})
    assert bad.status_code == 400 and "No projects found" in bad.text and "nope &lt;b&gt;" in bad.text
    assert "preview is gone" in web.get("/import/all/0000").text
    sid = page.url.path.rsplit("/", 1)[1]
    assert "Pick at least one" in web.post(f"/import/all/{sid}", data={}, headers={"referer": f"http://127.0.0.1:8765/import/all/{sid}"}).text
    assert nb.projects() == []


def test_hostile_text_is_escaped(web, nb):
    x = "<script>alert(1)</script>"
    page = web.post("/import/all", data={"ai": "other", "json": json.dumps(reply((f"Proj {x}", [fact(text=x)]), not_included=[x, '"&more=x']))})
    assert "<script>alert" not in page.text
    sid = page.url.path.rsplit("/", 1)[1]
    assert "<script>alert" not in web.post(f"/import/all/{sid}", data={"pick_0": "1", "name_0": "P"}).text


WORDS = ("amber basil cedar dune ember fjord grove harbor iris jade kelp lark maple nectar opal pine quartz reed sage tulip "
         "umber violet willow xenon yarrow zinc anchor beacon candle drum easel flute gable hinge inkwell jigsaw kiln ladder").split()


def test_large_import_is_quick_and_survives_a_rebuild(web, nb, tmp_path):
    rng = __import__("random").Random(7)
    body = reply(*[(f"Project {n}", [fact(text=" ".join(rng.sample(WORDS, 9))) for _ in range(15)]) for n in range(25)])
    page = web.post("/import/all", data={"ai": "chatgpt", "json": json.dumps(body)})
    start = time.time()
    done = web.post(page.url.path, data={f"pick_{n}": "1" for n in range(25)} | {f"name_{n}": f"Project {n}" for n in range(25)})
    assert "25 projects, 25 new." in done.text and 'class="count">375<' in done.text and time.time() - start < 15
    ids = " ".join(f["id"] for i in Imports(nb).imports() for f in Imports(nb).facts(i["id"]) if f["clean"])
    start = time.time()
    web.post("/review/accept-ready", data={"facts": ids})
    assert time.time() - start < 30
    total = sum(len(nb.entries(p["id"])) for p in nb.projects())
    assert total > 350
    again = mirror.rebuild(nb.dir, tmp_path / "copy")
    assert sum(len(again.entries(p["id"])) for p in again.projects()) == total
