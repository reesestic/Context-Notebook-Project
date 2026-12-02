"""Notebook core: projects and versioned entries."""

from __future__ import annotations

import os
import re
import secrets
import sqlite3
import unicodedata
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from . import db

KINDS = (
    "summary",
    "goal",
    "status",
    "decision",
    "question",
    "person",
    "link",
    "deadline",
    "event",
    "note",
    "lesson",
)
# One live entry per project. Writing another one adds a version to it.
KIND_WORDS = {k: k for k in KINDS} | {k + "s": k for k in KINDS} | {
    "summaries": "summary", "statuses": "status", "people": "person", "due": "deadline", "decided": "decision"}
SINGLETONS = ("summary", "status")
SOURCES = ("user", "claude", "codex", "chatgpt", "gemini", "import", "other")
STATES = ("active", "done", "retracted")
MAX_TEXT = 4000

_DATE = re.compile(r"^\d{4}-\d{2}-\d{2}([T ]\d{2}:\d{2})?$")


class NotebookError(ValueError):
    """Bad input. The message is written for the AI or person who sent it."""


def stamp(moment: datetime) -> str:
    return moment.astimezone(timezone.utc).isoformat(timespec="milliseconds").replace("+00:00", "Z")


def now() -> str:
    return stamp(datetime.now(timezone.utc))


def today() -> str:
    """The user's date, not UTC: a decision made at 9 PM in Boston is dated that day."""
    return datetime.now().astimezone().date().isoformat()


def local_date(timestamp: str) -> str:
    """Our UTC timestamps as the user's calendar date."""
    return datetime.fromisoformat(timestamp.replace("Z", "+00:00")).astimezone().date().isoformat()


def new_id(prefix: str) -> str:
    return f"{prefix}_{secrets.token_hex(4)}"


def slugify(name: str) -> str:
    plain = unicodedata.normalize("NFKD", name).encode("ascii", "ignore").decode()
    slug = re.sub(r"[^a-z0-9]+", "-", plain.lower()).strip("-")
    return slug[:60].strip("-")


def default_data_dir() -> Path:
    return Path(os.environ.get("PROJECT_NOTEBOOK_DIR") or "~/.project-notebook").expanduser()


def clean_text(value: Any, field: str, *, required: bool = True, limit: int = MAX_TEXT) -> str | None:
    if value is None or (isinstance(value, str) and not value.strip()):
        if required:
            raise NotebookError(f"{field} is empty.")
        return None
    if not isinstance(value, str):
        raise NotebookError(f"{field} must be text.")
    # no control characters, no half characters, and only one kind of line break
    value = re.sub("\r\n?|[\u2028\u2029\u0085\x0b\x0c]", "\n", value)
    value = "".join(ch for ch in value if ch in "\n\t" or unicodedata.category(ch) not in ("Cc", "Cs")).strip()
    if not value:
        if required:
            raise NotebookError(f"{field} is empty.")
        return None
    if len(value) > limit:
        raise NotebookError(f"{field} is {len(value)} characters. The limit is {limit}.")
    return value


def clean_line(value: Any, field: str, *, required: bool = True, limit: int = 200) -> str | None:
    """A name or label: one line, and nothing that could pass for markup in a file we write."""
    text = clean_text(value, field, required=required, limit=limit)
    if text is None:
        return None
    while "<!--" in text or "-->" in text:  # removing one can assemble another
        text = text.replace("<!--", "").replace("-->", "")
    text = " ".join(text.split()).lstrip("#").strip()
    if not text and required:
        raise NotebookError(f"{field} is empty.")
    return text or None


def clean_via(value: Any) -> str:
    return clean_line(value, "via", required=False, limit=200) and clean_line(value, "via")[:60] or "unknown"


def clean_date(value: Any) -> str | None:
    if value is None or value == "":
        return None
    text = str(value).strip()
    if not _DATE.match(text):
        raise NotebookError(f"date '{text}' must look like 2026-12-03 or 2026-12-03T14:00.")
    text = text.replace(" ", "T")
    try:
        datetime.fromisoformat(text)
    except ValueError as exc:
        raise NotebookError(f"date '{text}' is not a real date.") from exc
    return text


def clean_source(value: str) -> str:
    source = (value or "").strip().lower()
    if source not in SOURCES:
        raise NotebookError(f"source '{value}' must be one of: {', '.join(SOURCES)}.")
    return source


def written(versions: list[dict]) -> dict:
    """The version that says who an entry's present words are by. Ticking it off does not make you its author, and
    going back to earlier words is writing them again. When an AI had any part in the present text, reason or
    date, it is the AI: your edit of its date does not turn its sentence into yours."""
    at = len(versions) - 1
    while at > 0 and versions[at - 1]["text"] == versions[at]["text"]:
        at -= 1
    changed = [v for n, v in enumerate(versions) if n == at or (n > at and any(v[k] != versions[n - 1][k] for k in ("why", "date")))]
    by_ai = [v for v in changed if v["source"] != "user" or v["via"] not in ("app", "cli", "seed")]
    return by_ai[-1] if by_ai else changed[0]


class Notebook:
    """All reads and writes go through here, from MCP, the web app and the CLI alike."""

    def __init__(self, data_dir: Path | str | None = None, *, mirror: bool = True):
        self.dir = Path(data_dir).expanduser() if data_dir else default_data_dir()
        self.path = self.dir / "notebook.db"
        self.mirror_enabled = mirror
        db.initialize(self.path)

    # -- plumbing ---------------------------------------------------------

    def tx(self):
        return db.transaction(self.path)

    def read(self):
        return db.reading(self.path)

    def sync_mirror(self, project_id: str | None = None, workflow_id: str | None = None) -> None:
        if self.mirror_enabled:
            from . import mirror

            mirror.sync(self, project_id=project_id, workflow_id=workflow_id)

    # -- projects ---------------------------------------------------------

    def create_project(
        self, name: str, summary: str | None = None, *, source: str = "user", via: str = "app"
    ) -> dict:
        name = clean_line(name, "name", limit=120)
        source, via = clean_source(source), clean_via(via)
        project_id = slugify(name)
        if not project_id:
            raise NotebookError("name needs at least one letter or digit.")
        summary = clean_text(summary, "summary", required=False)
        with self.tx() as conn:
            if conn.execute("SELECT 1 FROM projects WHERE id=?", (project_id,)).fetchone():
                raise NotebookError(f"project '{project_id}' already exists.")
            conn.execute(
                "INSERT INTO projects(id,name,source,via,created_at) VALUES (?,?,?,?,?)",
                (project_id, name, source, via, now()),
            )
            if summary:
                self._insert(conn, project_id, "summary", summary, source=source, via=via)
        self.sync_mirror(project_id)
        return self.project(project_id)

    def resolve_project(self, ref: str) -> str:
        """Accept an id or a name. Fail with the list of real ids, so an AI can recover."""
        wanted = clean_text(ref, "project", limit=200)
        with self.read() as conn:
            rows = conn.execute("SELECT id, name FROM projects ORDER BY created_at").fetchall()
        for row in rows:
            if wanted == row["id"] or wanted.lower() == row["name"].lower():
                return row["id"]
        slug = slugify(wanted)
        for row in rows:
            if slug and slug == row["id"]:
                return row["id"]
        known = ", ".join(row["id"] for row in rows) or "none yet"
        raise NotebookError(f"no project '{wanted}'. Known projects: {known}.")

    def project(self, ref: str) -> dict:
        project_id = self.resolve_project(ref)
        with self.read() as conn:
            row = conn.execute("SELECT * FROM projects WHERE id=?", (project_id,)).fetchone()
        return dict(row)

    def projects(self) -> list[dict]:
        with self.read() as conn:
            rows = [dict(r) for r in conn.execute("SELECT * FROM projects ORDER BY created_at")]
        for row in rows:
            live = self.entries(row["id"])
            row["summary"] = next((e["text"] for e in live if e["kind"] == "summary"), None)
            row["status"] = next((e["text"] for e in live if e["kind"] == "status"), None)
            row["entry_count"] = len(live)
            row["open_questions"] = sum(e["kind"] == "question" for e in live)
            row["updated_at"] = max([e["created_at"] for e in live], default=row["created_at"])
            upcoming = sorted(
                e["date"] for e in live if e["kind"] == "deadline" and e["date"] and e["date"][:10] >= today()
            )
            row["next_deadline"] = upcoming[0] if upcoming else None
        return sorted(rows, key=lambda r: r["updated_at"], reverse=True)

    # -- entries ----------------------------------------------------------

    def _insert(
        self,
        conn: sqlite3.Connection,
        project_id: str,
        kind: str,
        text: str,
        *,
        source: str,
        via: str,
        why: str | None = None,
        key: str | None = None,
        date: str | None = None,
        state: str = "active",
        import_id: str | None = None,
        entry_id: str | None = None,
        created_at: str | None = None,
    ) -> str:
        if entry_id is None and kind in SINGLETONS:
            row = conn.execute(
                "SELECT entry_id FROM entries WHERE project_id=? AND kind=? LIMIT 1",
                (project_id, kind),
            ).fetchone()
            entry_id = row["entry_id"] if row else None
        version = 1
        if entry_id:
            row = conn.execute(
                "SELECT MAX(version) AS v FROM entries WHERE entry_id=?", (entry_id,)
            ).fetchone()
            version = (row["v"] or 0) + 1
        else:
            entry_id = new_id("e")
        conn.execute(
            "INSERT INTO entries(entry_id,version,project_id,kind,text,why,key,date,state,"
            "source,via,import_id,created_at) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?)",
            (entry_id, version, project_id, kind, text, why, key, date, state,
             source, via, import_id, created_at or now()),
        )
        return entry_id

    def add_entry(
        self,
        project: str,
        kind: str,
        text: str,
        *,
        source: str = "user",
        via: str = "app",
        why: str | None = None,
        key: str | None = None,
        date: str | None = None,
        import_id: str | None = None,
    ) -> dict:
        project_id = self.resolve_project(project)
        kind = (kind or "").strip().lower()
        if kind not in KINDS:
            raise NotebookError(f"kind '{kind}' must be one of: {', '.join(KINDS)}.")
        fields = dict(
            why=clean_text(why, "why", required=False),
            key=clean_line(key, "key", required=False, limit=80),
            date=clean_date(date),
            source=clean_source(source),
            via=clean_via(via),
            import_id=import_id,
        )
        text = clean_text(text, "text")
        with self.tx() as conn:
            entry_id = self._insert(conn, project_id, kind, text, **fields)
        self.sync_mirror(project_id)
        return self.entry(entry_id)

    def record_decision(
        self,
        project: str,
        decision: str,
        why: str,
        *,
        source: str = "user",
        via: str = "app",
        date: str | None = None,
    ) -> dict:
        clean_text(why, "why")
        return self.add_entry(
            project, "decision", decision, why=why, source=source, via=via,
            date=date or today(),
        )

    def edit_entry(
        self,
        entry_id: str,
        *,
        source: str = "user",
        via: str = "app",
        import_id: str | None = None,
        shown: int | None = None,
        by_ai: bool = False,
        **changes: Any,
    ) -> dict:
        """Add a version. `shown` is the version the page showed: if there is a newer one, refuse. Fields not named in `changes` stay. why, date or key set to None are cleared."""
        source, via = clean_source(source), clean_via(via)
        editable = ("text", "why", "key", "date", "state")
        for name in changes:
            if name not in editable:
                raise NotebookError(f"cannot edit '{name}'.")
        with self.tx() as conn:  # read inside the write lock, so two editors cannot lose a field
            row = conn.execute(
                "SELECT * FROM entries WHERE entry_id=? ORDER BY version DESC LIMIT 1", (entry_id,)
            ).fetchone()
            if not row:
                raise NotebookError(f"no entry '{entry_id}'.")
            current = dict(row)
            if shown is not None and shown != current["version"]:
                raise NotebookError("this changed after the page was loaded. Look at it again.")
            if by_ai and current["state"] == "retracted" and current["via"] in ("app", "cli"):
                raise NotebookError("the user removed this entry. They can put it back in the notebook app.")
            if by_ai and current["state"] == "done" and current["via"] in ("app", "cli") and changes.get("state") == "active":
                raise NotebookError("the user closed this entry. They can open it again in the notebook app.")
            merged = {k: current[k] for k in editable}
            merged.update({k: v for k, v in changes.items() if v is not None or k in ("why", "date", "key")})
            merged["text"] = clean_text(merged["text"], "text")
            merged["why"] = clean_text(merged["why"], "why", required=False)
            merged["date"] = clean_date(merged["date"])
            if current["kind"] == "deadline" and current["date"] and not merged["date"]:
                raise NotebookError("a deadline needs a date.")
            if merged["state"] not in STATES:
                raise NotebookError(f"state must be one of: {', '.join(STATES)}.")
            if all(merged[k] == current[k] for k in merged):
                return current
            self._insert(
                conn, current["project_id"], current["kind"], merged["text"], why=merged["why"],
                key=merged["key"], date=merged["date"], state=merged["state"], source=source,
                via=via, import_id=import_id or current["import_id"], entry_id=entry_id,
            )
        self.sync_mirror(current["project_id"])
        return self.entry(entry_id)

    def entry(self, entry_id: str) -> dict:
        with self.read() as conn:
            row = conn.execute(
                "SELECT * FROM entries WHERE entry_id=? ORDER BY version DESC LIMIT 1", (entry_id,)
            ).fetchone()
        if not row:
            raise NotebookError(f"no entry '{entry_id}'.")
        return dict(row)

    def entry_history(self, entry_id: str) -> list[dict]:
        self.entry(entry_id)
        with self.read() as conn:
            rows = conn.execute(
                "SELECT * FROM entries WHERE entry_id=? ORDER BY version", (entry_id,)
            ).fetchall()
        return [dict(r) for r in rows]

    def entries(
        self,
        project: str,
        *,
        kind: str | None = None,
        include_done: bool = False,
        include_retracted: bool = False,
    ) -> list[dict]:
        """Latest version of each entry, oldest first by when the entry was first written."""
        project_id = self.resolve_project(project)
        sql = (
            "SELECT e.*, f.created_at AS first_at FROM entries e "
            "JOIN entries f ON f.entry_id=e.entry_id AND f.version=1 "
            "WHERE e.project_id=? AND e.version="
            "(SELECT MAX(version) FROM entries WHERE entry_id=e.entry_id)"
        )
        args: list[Any] = [project_id]
        if kind:
            sql += " AND e.kind=?"
            args.append(kind)
        with self.read() as conn:
            rows = [dict(r) for r in conn.execute(sql + " ORDER BY f.row_id", args)]
            edited = [r for r in rows if r["version"] > 1]
            for row in edited:  # ticking something off does not make you its author
                versions = [dict(v) for v in conn.execute("SELECT * FROM entries WHERE entry_id=? ORDER BY version", (row["entry_id"],))]
                wrote = written(versions)
                row["author"], row["author_via"], row["written_at"] = wrote["source"], wrote["via"], wrote["created_at"]
        keep = {"active"} | ({"done"} if include_done else set())
        keep |= {"retracted"} if include_retracted else set()
        return [r for r in rows if r["state"] in keep]

    def timeline(self, project: str, limit: int | None = None) -> list[dict]:
        """Every version ever written, newest first."""
        project_id = self.resolve_project(project)
        with self.read() as conn:
            rows = conn.execute(
                "SELECT * FROM entries WHERE project_id=? ORDER BY row_id DESC"
                + (f" LIMIT {int(limit)}" if limit else ""),
                (project_id,),
            ).fetchall()
        return [dict(r) for r in rows]

    def search(self, query: str | None, *, project: str | None = None, kind: str | None = None,
               limit: int = 20) -> list[dict]:
        """Rank live entries by how many of the query words they contain. The name of a kind ('deadlines') and a
        date ('Dec 3') count too. With only a kind argument, list that kind newest first."""
        query = clean_text(query, "query", required=kind is None, limit=200) or ""
        if kind is not None and kind not in KINDS:
            raise NotebookError(f"kind '{kind}' must be one of: {', '.join(KINDS)}.")
        from .imports import dates_in, _strip_dates  # here, because imports needs this module

        dates = dates_in(query)
        plain = " ".join(_strip_dates(query).split()).lower() if dates else query.lower()
        words = [w for w in re.findall(r"\w+", plain) if len(w) > 1] or ([plain] if plain else [])
        kinds = {KIND_WORDS[w] for w in words if w in KIND_WORDS} if kind is None else set()
        project_ids = [self.resolve_project(project)] if project else [p["id"] for p in self._ids()]
        hits = []
        for project_id in project_ids:
            for entry in self.entries(project_id, kind=kind, include_done=True):
                hay = " ".join(filter(None, (entry["text"], entry["why"], entry["key"]))).lower()
                score = sum(w in hay for w in words) + (2 if plain and plain in hay else 0) if query else 1
                score += 2 * (entry["kind"] in kinds)
                if dates:
                    theirs = dates_in(f"{entry['date'] or ''} {entry['text']}")
                    score += 3 * any(a[1:] == b[1:] and (None in (a[0], b[0]) or a[0] == b[0]) for a in dates for b in theirs)
                if score:
                    hits.append({**entry, "score": score})
        hits.sort(key=lambda h: (h["score"], h["row_id"]), reverse=True)
        return hits[: max(1, min(int(limit), 100))]

    def _ids(self) -> list[dict]:
        with self.read() as conn:
            return [dict(r) for r in conn.execute("SELECT id FROM projects ORDER BY created_at")]

    # -- backup -----------------------------------------------------------

    def backup(self, target: Path | str) -> Path:
        target = Path(target).expanduser()
        if target.exists():
            raise NotebookError(f"{target} already exists. Pick a new file name.")
        target.parent.mkdir(parents=True, exist_ok=True)
        with self.read() as conn:
            conn.execute("VACUUM INTO ?", (str(target),))
        return target
