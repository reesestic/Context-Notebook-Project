"""Claude's server, Codex's server and the web app all write to one file at once."""

import subprocess
import sys

WRITER = """
import sys
from notebook.store import Notebook
nb = Notebook(sys.argv[1])
for i in range(15):
    nb.add_entry("demo-project", "note", f"{sys.argv[2]}-{i}", source="codex", via=sys.argv[2])
    nb.add_entry("demo-project", "status", f"{sys.argv[2]}-{i}", source="codex", via=sys.argv[2])
"""


def test_parallel_processes_lose_nothing(nb, project):
    procs = [subprocess.Popen([sys.executable, "-c", WRITER, str(nb.dir), name], stderr=subprocess.PIPE)
             for name in ("a", "b", "c", "d")]
    for p in procs:
        _, err = p.communicate(timeout=120)
        assert p.returncode == 0, err.decode()
    assert len(nb.entries(project, kind="note")) == 60
    status = nb.entries(project, kind="status")
    assert len(status) == 1 and len(nb.entry_history(status[0]["entry_id"])) == 60
    lines = (nb.dir / "projects" / project / "history.jsonl").read_text().splitlines()
    assert len(lines) == 1 + 1 + 120  # header, summary, entries: mirror matches the database
