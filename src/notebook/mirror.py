"""Plain-file mirror. Everything in the database is also readable without this app.

  projects/<id>/project.md      for people
  projects/<id>/history.jsonl   every entry version, in order
  projects/<id>/imports.json    imports, facts and review actions
  projects/<id>/activation.json which workflows are on
  workflows/<id>.md / .json     each card, all versions and events

`rebuild` turns the JSON files back into a database, which is how we know the
mirror is complete and not just a summary.
"""

from __future__ import annotations

import json
import os
import shutil
import tempfile
import time
from contextlib import contextmanager
from pathlib import Path

from . import db
from .store import Notebook, NotebookError, written

TITLES = {
    "summary": "Summary", "status": "Status", "goal": "Goals", "deadline": "Deadlines",
    "decision": "Decisions", "question": "Open questions", "person": "People and roles",
    "link": "Links", "lesson": "Lessons", "note": "Notes", "event": "Timeline events",
}


def _write(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp = tempfile.mkstemp(dir=path.parent, prefix=".tmp-")
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as fh:
            fh.write(text)
        os.replace(tmp, path)
    except BaseException:
        Path(tmp).unlink(missing_ok=True)
        raise


def _json(value) -> str:
    return json.dumps(value, indent=2, ensure_ascii=False) + "\n"


@contextmanager
def _lock(nb: Notebook):
    """Serialize mirror writers across processes. The last one always writes the latest data."""
    lock_path = nb.dir / ".mirror.lock"
    if os.name == "nt":
        import msvcrt

        with open(lock_path, "a+b") as fh:
            fh.seek(0, os.SEEK_END)
            if fh.tell() == 0:
                fh.write(b"\0")
                fh.flush()
            deadline = time.monotonic() + 120
            while True:
                fh.seek(0)
                try:
                    msvcrt.locking(fh.fileno(), msvcrt.LK_NBLCK, 1)
                    break
                except OSError:
                    if time.monotonic() >= deadline:
                        raise TimeoutError("timed out waiting for the notebook mirror lock")
                    time.sleep(0.01)
            try:
                yield
            finally:
                fh.seek(0)
                msvcrt.locking(fh.fileno(), msvcrt.LK_UNLCK, 1)
    else:
        import fcntl

        with open(lock_path, "w") as fh:
            fcntl.flock(fh, fcntl.LOCK_EX)
            try:
                yield
            finally:
                fcntl.flock(fh, fcntl.LOCK_UN)


def _rows(conn, sql: str, *args) -> list[dict]:
    return [dict(r) for r in conn.execute(sql, args)]


def sync(nb: Notebook, project_id: str | None = None, workflow_id: str | None = None) -> None:
    with _lock(nb):
        if project_id:
            _sync_project(nb, project_id)
        if workflow_id:
            _sync_workflow(nb, workflow_id)


def sync_all(nb: Notebook) -> None:
    with nb.read() as conn:
        pids = [r["id"] for r in conn.execute("SELECT id FROM projects")]
        wids = [r["workflow_id"] for r in conn.execute("SELECT DISTINCT workflow_id FROM workflow_versions")]
    with _lock(nb):
        for pid in pids:
            _sync_project(nb, pid)
        for wid in wids:
            _sync_workflow(nb, wid)


def replace_all(nb: Notebook) -> None:
    """Rewrite every file from the database, dropping files for things that no longer exist."""
    with _lock(nb):
        for name in ("projects", "workflows"):
            shutil.rmtree(nb.dir / name, ignore_errors=True)
    sync_all(nb)


def _sync_project(nb: Notebook, project_id: str) -> None:
    base = nb.dir / "projects" / project_id
    with nb.read() as conn:
        conn.execute("BEGIN")
        project = _rows(conn, "SELECT * FROM projects WHERE id=?", project_id)[0]
        history = _rows(conn, "SELECT * FROM entries WHERE project_id=? ORDER BY row_id", project_id)
        imports = _rows(conn, "SELECT * FROM imports WHERE project_id=? ORDER BY created_at, id", project_id)
        facts = _rows(conn, "SELECT f.* FROM import_facts f JOIN imports i ON i.id=f.import_id "
                            "WHERE i.project_id=? ORDER BY f.import_id, f.idx", project_id)
        actions = _rows(conn, "SELECT a.* FROM review_actions a JOIN import_facts f ON f.id=a.fact_id "
                              "JOIN imports i ON i.id=f.import_id WHERE i.project_id=? ORDER BY a.row_id", project_id)
        activation = _rows(conn, "SELECT * FROM activation_events WHERE project_id=? ORDER BY row_id", project_id)
        conn.execute("COMMIT")
    _write(base / "history.jsonl", "".join(
        json.dumps(row, ensure_ascii=False) + "\n" for row in [{"project": project}, *history]))
    _write(base / "imports.json", _json({"imports": imports, "facts": facts, "actions": actions}))
    _write(base / "activation.json", _json(activation))
    _write(base / "project.md", _project_md(project, history))


def _project_md(project: dict, history: list[dict]) -> str:
    versions: dict[str, list[dict]] = {}
    for row in history:
        versions.setdefault(row["entry_id"], []).append(row)
    latest = {}
    for eid, rows in versions.items():
        by = written(rows)
        latest[eid] = {**rows[-1], "author": by["source"], "author_via": by["via"]}
    out = [f"# {project['name']}", "", f"Project id: `{project['id']}`", ""]
    for kind, title in TITLES.items():
        rows = [e for e in latest.values() if e["kind"] == kind and e["state"] != "retracted"]
        if not rows:
            continue
        out += [f"## {title}", ""]
        for e in rows:
            bits = [" ".join(e["text"].split())]  # one line, so a line break cannot start a fake entry
            if e["date"]:
                bits.insert(0, f"**{e['date']}**")
            if e["state"] == "done":
                bits.append("(done)")
            out.append("- " + " ".join(bits))
            if e["why"]:
                out.append(f"  - Why: {' '.join(e['why'].split())}")
            out.append(f"  - From {e['author']} via {e['author_via']}, {e['created_at']}, "
                       f"{e['entry_id']} v{e['version']}")
        out.append("")
    return "\n".join(out)


def _sync_workflow(nb: Notebook, workflow_id: str) -> None:
    with nb.read() as conn:
        conn.execute("BEGIN")
        versions = _rows(conn, "SELECT * FROM workflow_versions WHERE workflow_id=? ORDER BY row_id", workflow_id)
        events = _rows(conn, "SELECT * FROM workflow_events WHERE workflow_id=? ORDER BY row_id", workflow_id)
        conn.execute("COMMIT")
    base = nb.dir / "workflows"
    _write(base / f"{workflow_id}.json", _json({"versions": versions, "events": events}))
    from .workflows import Workflows

    card = Workflows(nb).get(workflow_id)
    out = [f"# {card['name']}", "", card["purpose"], "", f"Use when: {card['when_to_use']}", "",
           f"State: {card['state']}, version {card['version']}", ""]
    for n, step in enumerate(card["steps"], 1):
        out.append(f"{n}. {step['do']}")
        if step["done_when"]:
            out.append(f"   - Done when: {step['done_when']}")
    if card["citation_url"]:
        out += ["", f"Source: [{card['citation_title']}]({card['citation_url']})"]
    _write(base / f"{workflow_id}.md", "\n".join(out) + "\n")


def _insert(conn, table: str, row: dict) -> None:
    known = {r["name"] for r in conn.execute(f"PRAGMA table_info({table})")}
    cols = [c for c in row if c in known]
    conn.execute(f"INSERT INTO {table}({','.join(cols)}) VALUES ({','.join('?' * len(cols))})",
                 [row[c] for c in cols])


def rebuild(source: Path | str, target: Path | str) -> Notebook:
    """Build a fresh notebook in `target` from the plain files in `source`."""
    source, target = Path(source).expanduser(), Path(target).expanduser()
    if not any((source / "projects").glob("*/history.jsonl")) and not any((source / "workflows").glob("*.json")):
        raise NotebookError(f"no notebook files found in {source}.")
    if (target / "notebook.db").exists():
        raise NotebookError(f"{target} already holds a notebook. Rebuild into an empty folder.")
    nb = Notebook(target)
    try:
        _load(nb, source)
    except BaseException:  # a half-built notebook must not look like a real one
        for leftover in target.glob("notebook.db*"):
            leftover.unlink()
        raise
    sync_all(nb)
    return nb


def _load(nb: Notebook, source: Path) -> None:
    with db.transaction(nb.path) as conn:
        entries, actions, activation = [], [], []
        for base in sorted(p for p in (source / "projects").glob("*") if (p / "history.jsonl").is_file()):
            lines = (base / "history.jsonl").read_text(encoding="utf-8").split("\n")
            rows = [json.loads(line) for line in lines if line.strip()]
            _insert(conn, "projects", rows[0]["project"])
            entries += rows[1:]
            data = json.loads((base / "imports.json").read_text(encoding="utf-8"))
            for row in data["imports"]:
                _insert(conn, "imports", row)
            for row in data["facts"]:
                _insert(conn, "import_facts", row)
            actions += data["actions"]
            decided: set[str] = set()  # an early version could record two decisions for one fact; the first one counts
            actions = [a for a in sorted(actions, key=lambda r: r["row_id"])
                       if a["fact_id"] not in decided and not decided.add(a["fact_id"])]
            activation += json.loads((base / "activation.json").read_text(encoding="utf-8"))
        versions, events = [], []
        for path in sorted((source / "workflows").glob("*.json")):
            data = json.loads(path.read_text(encoding="utf-8"))
            versions += data["versions"]
            events += data["events"]
        for table, rows in (("entries", entries), ("review_actions", actions),
                            ("activation_events", activation), ("workflow_versions", versions),
                            ("workflow_events", events)):
            for row in sorted(rows, key=lambda r: r["row_id"]):
                _insert(conn, table, row)
