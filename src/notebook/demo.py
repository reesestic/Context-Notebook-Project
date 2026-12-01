"""Demo data. `reset` puts demo/data back to what demo/seed says."""

from __future__ import annotations

import json
import shutil
import tempfile
from datetime import datetime, timedelta
from pathlib import Path

from . import db, mirror, seeds
from .store import Notebook, now, slugify, stamp
from .workflows import Workflows

ROOT = Path(__file__).resolve().parents[2]
SEED = ROOT / "demo" / "seed" / "projects.json"
DATA = ROOT / "demo" / "data"


OURS = {"notebook.db", "notebook.db-wal", "notebook.db-shm", "projects", "workflows", ".mirror.lock", "mcp.json",
        ".DS_Store"}


def _check_is_demo(target: Path) -> None:
    """Only ever delete a folder that holds nothing but our own files."""
    if target.is_symlink():
        raise OSError(f"{target} is a symbolic link. Not deleting it.")
    strange = sorted(p.name for p in target.iterdir() if p.name not in OURS) if target.exists() else []
    if strange:
        raise OSError(f"{target} holds {', '.join(strange[:3])}, so it does not look like demo data. Not deleting it.")


def reset(target: Path | None = None) -> str:
    """Put the demo data back in one database transaction.

    Not by swapping folders: a server with the old file open can crash when its
    memory-mapped WAL index disappears. This way readers see the old data or the new."""
    target = target or DATA
    _check_is_demo(target)
    with tempfile.TemporaryDirectory(prefix="notebook-demo-") as tmp:
        fresh = Path(tmp) / "data"
        message = _build(fresh, target)
        nb = Notebook(target, mirror=False)
        conn = db.connect(nb.path)
        try:
            conn.execute("ATTACH ? AS fresh", (str(fresh / "notebook.db"),))
            conn.execute("BEGIN IMMEDIATE")
            triggers = conn.execute("SELECT name, sql FROM main.sqlite_master WHERE type='trigger'").fetchall()
            for row in triggers:
                conn.execute(f"DROP TRIGGER main.{row['name']}")
            conn.execute("PRAGMA defer_foreign_keys = ON")
            for table in (*reversed(db.APPEND_ONLY), "meta"):
                conn.execute(f"DELETE FROM main.{table}")
            conn.execute("DELETE FROM main.sqlite_sequence")
            for table in (*db.APPEND_ONLY, "meta"):
                conn.execute(f"INSERT INTO main.{table} SELECT * FROM fresh.{table}")
            for row in triggers:
                conn.execute(row["sql"])
            conn.execute("COMMIT")
        except BaseException:
            if conn.in_transaction:
                conn.execute("ROLLBACK")
            raise
        finally:
            conn.close()
        mirror.replace_all(nb)
        if target == DATA:
            shutil.copy(fresh / "mcp.json", DATA / "mcp.json")
    return message


def _build(folder: Path, target: Path) -> str:
    nb = Notebook(folder, mirror=False)
    seeds.install(nb)
    wf = Workflows(nb)
    count = 0
    for project in json.loads(SEED.read_text(encoding="utf-8")):
        nb.create_project(project["name"])
        pid = slugify(project["name"])
        clock = datetime(2026, 11, 1, 10, 0).astimezone()  # demo data: written on the day it is about, in order
        for e in project["entries"]:
            if e["kind"] in ("event", "decision") and e.get("date"):
                clock = max(clock, datetime.fromisoformat(e["date"]).replace(hour=10).astimezone())
            clock += timedelta(minutes=23)
            with nb.tx() as conn:
                nb._insert(conn, pid, e["kind"], e["text"], source=e["source"], via=e.get("via", "seed"), why=e.get("why"),
                           key=e.get("key"), date=e.get("date"), created_at=min(stamp(clock), now()))
            count += 1
        for wid in project["workflows_on"]:
            wf.activate(pid, wid, True, source="user", via="seed")
    with nb.tx() as conn:  # lets the app tell the starting data from what happens on stage
        conn.execute("INSERT OR REPLACE INTO meta(key, value) VALUES ('demo_seeded_at', ?)", (now(),))

    if target == DATA:  # lets `claude --mcp-config` work from any folder on stage
        server = {"command": "uv", "args": ["run", "--quiet", "--directory", str(ROOT), "notebook-mcp"],
                  "env": {"PROJECT_NOTEBOOK_DIR": str(DATA)}}
        (folder / "mcp.json").write_text(json.dumps({"mcpServers": {"project-notebook": server}}, indent=2), encoding="utf-8")
    return f"demo data reset in {target}: {len(nb.projects())} projects, {count} entries, {len(wf.list())} workflows"
