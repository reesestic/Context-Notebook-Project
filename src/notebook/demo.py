"""Demo data. `reset` deletes demo/data and builds it again from demo/seed."""

from __future__ import annotations

import json
import shutil
from pathlib import Path

from . import seeds
from .store import Notebook, now, slugify
from .workflows import Workflows

ROOT = Path(__file__).resolve().parents[2]
SEED = ROOT / "demo" / "seed" / "projects.json"
DATA = ROOT / "demo" / "data"


def reset(target: Path | None = None) -> str:
    target = target or DATA
    if target.exists():
        # only ever delete a folder that is clearly one of our notebooks
        names = {p.name for p in target.iterdir()}
        if names and "notebook.db" not in names:
            raise OSError(f"{target} does not look like demo data. Not deleting it.")
        shutil.rmtree(target)
    nb = Notebook(target, mirror=False)
    seeds.install(nb)
    wf = Workflows(nb)
    count = 0
    for project in json.loads(SEED.read_text(encoding="utf-8")):
        nb.create_project(project["name"])
        pid = slugify(project["name"])
        for e in project["entries"]:
            nb.add_entry(pid, e["kind"], e["text"], source=e["source"], via=e.get("via", "seed"),
                         why=e.get("why"), key=e.get("key"), date=e.get("date"))
            count += 1
        for wid in project["workflows_on"]:
            wf.activate(pid, wid, True, source="user", via="seed")
    with nb.tx() as conn:  # lets the app tell the starting data from what happens on stage
        conn.execute("INSERT OR REPLACE INTO meta(key, value) VALUES ('demo_seeded_at', ?)", (now(),))
    from .mirror import sync_all

    sync_all(nb)
    if target == DATA:  # lets `claude --mcp-config` work from any folder on stage
        server = {"command": "uv", "args": ["run", "--quiet", "--directory", str(ROOT), "notebook-mcp"],
                  "env": {"PROJECT_NOTEBOOK_DIR": str(DATA)}}
        (DATA / "mcp.json").write_text(json.dumps({"mcpServers": {"project-notebook": server}}, indent=2), encoding="utf-8")
    return f"demo data reset in {target}: {len(nb.projects())} projects, {count} entries, {len(wf.list())} workflows"
