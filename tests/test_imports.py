import json

import pytest

from notebook import mirror
from notebook.imports import Imports, dates_in, numbers_in, parse
from notebook.store import NotebookError


def fact(kind, text, **over):
    base = dict(kind=kind, text=text, confidence="high",
                evidence={"type": "user_said", "detail": "User said so in chat"})
    base.update(over)
    return {k: v for k, v in base.items() if v is not None}


def export(*facts, ai="chatgpt", project="Demo Project"):
    return {"schema_version": "1.0", "ai": ai, "project": project, "facts": list(facts)}


@pytest.fixture
def filled(nb, project):
    nb.add_entry(project, "deadline", "Final presentation", date="2026-12-03T14:00", key="presentation date")
    nb.add_entry(project, "deadline", "Submit the ZIP", date="2026-12-13")
    nb.record_decision(project, "Store data in SQLite", "One file to copy")
    nb.add_entry(project, "person", "Dana Reyes writes the evaluation")
    nb.add_entry(project, "note", "The survey had 40 responses")
    nb.add_entry(project, "link", "Course page https://example.edu/course")
    return project


@pytest.fixture
def one(nb, filled):
    def run(f):
        imp = Imports(nb)
        result = imp.run(export(f))
        return imp.facts(result["import_id"])[0]
    return run


# -- schema ---------------------------------------------------------------


@pytest.mark.parametrize("bad, message", [
    ("", "paste"), ("hello", "no JSON"), ('{"a": ', "no JSON"), ('{"a": ,}', "broken at line 1"),
    ({"schema_version": "9"}, "schema 1.0"), (export(), "schema 1.0"),
    (export(fact("banana", "x")), "banana"), (export(fact("note", "x", confidence="sure")), "sure"),
    (export({**fact("note", "x"), "sql": "drop"}), "sql"),
    (export(fact("deadline", "x", date="soon")), "soon"),
])
def test_schema(bad, message):
    with pytest.raises(NotebookError, match=message):
        parse(bad)


def test_fenced_reply_with_chat_around_it():
    text = "Sure! Here you go:\n```json\n" + json.dumps(export(fact("note", "hi"))) + "\n```\nAnything else?"
    assert parse(text)["facts"][0]["text"] == "hi"


def test_deeply_nested_json_is_refused():
    with pytest.raises(NotebookError):
        parse('{"a":' * 100000 + "1" + "}" * 100000)


# -- classification ---------------------------------------------------------


@pytest.mark.parametrize("f, label", [
    (fact("note", "The survey had 40 responses"), "duplicate"),
    (fact("note", "survey had 40 responses."), "duplicate"),
    (fact("note", "The survey had 55 responses"), "conflict"),
    (fact("deadline", "Final presentation is on December 3", date="2026-12-03"), "duplicate"),
    (fact("deadline", "Final presentation", date="2026-12-05"), "conflict"),
    (fact("deadline", "Talk in class", date="2026-12-10", key="Presentation date"), "conflict"),
    (fact("deadline", "Submit the ZIP on Dec 13"), "duplicate"),
    (fact("deadline", "Submit the ZIP by December 15, 2026"), "conflict"),
    (fact("decision", "Store data in Postgres"), "conflict"),
    (fact("decision", "Do not store data in SQLite"), "conflict"),
    (fact("person", "Dana Reyes designs the slides"), "conflict"),
    (fact("person", "Sam Ito writes the evaluation"), "conflict"),
    (fact("person", "Lee Park handles audio"), "new"),
    (fact("link", "https://example.edu/course/"), "duplicate"),
    (fact("goal", "Cut the time spent re-explaining context"), "new"),
    (fact("note", "The venue has a projector and two microphones"), "new"),
])
def test_classify(one, f, label):
    got = one(f)
    assert got["classification"] == label, got["reason"]


@pytest.mark.parametrize("f, expected", [
    (fact("note", "x y z", evidence=None), "no evidence given"),
    (fact("note", "x y z", evidence={"type": "inferred", "detail": "guess"}), "evidence is inferred"),
    (fact("note", "x y z", evidence={"type": "document"}), "evidence has no detail"),
    (fact("note", "x y z", confidence="low"), "low confidence"),
    (fact("note", "Budget is $900"), "a number"),
    (fact("note", "Met with Pat Quinn"), "a name"),
    (fact("note", "See https://bad.example/x"), "a link"),
])
def test_flags(one, f, expected):
    assert any(expected in flag for flag in one(f)["flags"])


def test_clean_fact_has_no_flags(one):
    got = one(fact("goal", "Make the notebook pleasant to read"))
    assert got["clean"] and got["flags"] == []


def test_date_and_number_parsing():
    assert dates_in("due Dec. 3rd, 2026 and 13 December") == {(2026, 12, 3), (None, 12, 13)}
    assert numbers_in("$1,200 for twelve people on Dec 3, 5k later") == {1200.0, 12.0, 5000.0}


# -- review -----------------------------------------------------------------


def test_nothing_merges_without_user(nb, filled):
    before = nb.entries(filled)
    Imports(nb).run(export(fact("goal", "Brand new goal"), fact("deadline", "Final presentation", date="2026-12-09")))
    assert nb.entries(filled) == before


def test_accept_clean_only_takes_clean_ones(nb, filled):
    imp = Imports(nb)
    r = imp.run(export(fact("goal", "Make it pleasant to read"), fact("note", "Invented thing", evidence=None),
                       fact("deadline", "Final presentation", date="2026-12-09")))
    assert (r["clean"], r["waiting"]) == (1, 3)
    assert imp.accept_clean(r["import_id"]) == 1
    e = nb.entries(filled, kind="goal")[0]
    assert (e["source"], e["via"], e["import_id"]) == ("chatgpt", "import", r["import_id"])
    assert len(imp.queue(filled)) == 2


def test_use_import_adds_a_version_and_keeps_the_old_one(nb, filled):
    imp = Imports(nb)
    r = imp.run(export(fact("deadline", "Final presentation", date="2026-12-05")))
    f = imp.queue()[0]
    with pytest.raises(NotebookError, match="pick one"):
        imp.resolve(f["id"], "accept")
    imp.resolve(f["id"], "use_import")
    e = [x for x in nb.entries(filled, kind="deadline") if x["key"]][0]
    assert e["date"] == "2026-12-05" and e["version"] == 2 and e["import_id"] == r["import_id"]
    assert nb.entry_history(e["entry_id"])[0]["date"] == "2026-12-03T14:00"


def test_keep_notebook_changes_nothing(nb, filled):
    imp = Imports(nb)
    imp.run(export(fact("deadline", "Final presentation", date="2026-12-05")))
    before = nb.entries(filled)
    imp.resolve(imp.queue()[0]["id"], "keep_notebook")
    assert nb.entries(filled) == before and imp.queue() == []


def test_keep_both_and_reject(nb, filled):
    imp = Imports(nb)
    imp.run(export(fact("note", "The survey had 55 responses"), fact("note", "Wild claim", evidence=None)))
    for f in imp.queue():
        if f["classification"] == "conflict":  # a contradiction is one or the other, whatever is asked for
            with pytest.raises(NotebookError, match="pick one"):
                imp.resolve(f["id"], "keep_both")
        imp.resolve(f["id"], "keep_notebook" if f["classification"] == "conflict" else "reject")
    assert len(nb.entries(filled, kind="note")) == 1
    assert nb.search("Wild") == []


def test_a_choice_is_final_and_recorded(nb, filled):
    imp = Imports(nb)
    imp.run(export(fact("goal", "One goal here")))
    fid = imp.queue()[0]["id"]
    imp.resolve(fid, "reject")
    with pytest.raises(NotebookError, match="already decided"):
        imp.resolve(fid, "accept")


def test_second_fact_is_rechecked_after_the_first_is_accepted(nb, filled):
    imp = Imports(nb)
    r = imp.run(export(fact("goal", "Reach readers in two states"), fact("goal", "Reach readers in two states.")))
    first, second = imp.facts(r["import_id"])
    imp.resolve(first["id"], "accept")
    assert imp.facts(r["import_id"])[1]["classification"] == "duplicate"
    assert imp.accept_clean(r["import_id"]) == 0


def test_same_export_twice_is_refused(nb, filled):
    imp = Imports(nb)
    imp.run(export(fact("goal", "g one")))
    with pytest.raises(NotebookError, match="already imported"):
        imp.run(json.dumps(export(fact("goal", "g one"))))


def test_edit_while_accepting(nb, filled):
    imp = Imports(nb)
    imp.run(export(fact("goal", "Teh goal")))
    imp.resolve(imp.queue()[0]["id"], "accept", text="The goal")
    assert nb.entries(filled, kind="goal")[0]["text"] == "The goal"


def test_wrong_project_is_caught(nb, filled):
    nb.create_project("Other")
    r = Imports(nb).run(export(fact("goal", "g")), project="other")
    assert r["name_mismatch"] == "Demo Project"
    with pytest.raises(NotebookError, match="Known projects"):
        Imports(nb).run(export(fact("goal", "g"), project="Nope"))


def test_imports_survive_rebuild(nb, filled, tmp_path):
    imp = Imports(nb)
    imp.run(export(fact("goal", "keep me"), fact("note", "later", evidence=None)))
    imp.resolve(imp.queue()[0]["id"], "reject")
    again = Imports(mirror.rebuild(nb.dir, tmp_path / "re"))
    assert len(again.queue()) == 1 and again.imports()[0]["facts"] == 2


# -- causes of the mistakes on held-out set 1, as general cases ----------------


@pytest.mark.parametrize("entry, claim, label", [
    (("note", "Trip cost is $840, of which $500 is the deposit"), ("note", "Trip cost is $910, including the $500 deposit"), "conflict"),
    (("person", "Ana Diaz at North Hall is the room contact"), ("person", "Ben Cole at North Hall is the room contact"), "conflict"),
    (("note", "The shuttle runs from Main Gate to West Lot every hour"), ("note", "The shuttle runs from West Lot to Main Gate every hour"), "conflict"),
    (("note", "The shuttle runs from Main Gate to West Lot every hour"), ("note", "Shuttle runs from Main Gate to West Lot every hour"), "duplicate"),
])
def test_partial_overlap_is_not_agreement(nb, project, entry, claim, label):
    nb.add_entry(project, *entry)
    imp = Imports(nb)
    r = imp.run(export(fact(*claim)))
    assert imp.facts(r["import_id"])[0]["classification"] == label


def test_close_neighbor_blocks_add_all_and_is_shown(nb, project):
    nb.add_entry(project, "note", "Staffing plan needs 45 volunteers on event night")
    imp = Imports(nb)
    r = imp.run(export(fact("note", "For event night we expect volunteers to number many, per the staffing sheet"),
                       fact("note", "The poster uses green ink")))
    a, b = imp.facts(r["import_id"])
    assert a["classification"] == "conflict" or (a["near"] and not a["clean"])
    assert b["clean"] and imp.accept_clean(r["import_id"]) == 1
