"""Workflow cards: versioned, reviewed by the user, switched on per project.

States come from an append-only event log, never from editing a row:
  pending   saved by an AI, or drafted from a URL or from history. Not loadable.
  active    the user approved it. Can be switched on for a project.
  discarded the user said no. Kept in history, hidden from lists.
Only `approve`, `discard`, `set_current` and `tweak` change state, and the MCP
server does not expose them. That keeps a person between any page or model
output and the steps that load into every AI's context.
"""

from __future__ import annotations

import difflib
import json
import re
from typing import Any
from urllib.parse import urlsplit

from .store import Notebook, NotebookError, clean_line, clean_source, clean_text, clean_via, now, slugify

SOURCE_TYPES = ("research", "learned", "user")
DONE_WHEN_FROM = ("source", "team")
MAX_STEPS = 15


def clean_url(url: Any) -> str:
    url = clean_text(url, "citation url", limit=2000)
    try:
        parts = urlsplit(url)
    except ValueError as exc:
        raise NotebookError(f"'{url[:100]}' is not a valid URL.") from exc
    if parts.scheme not in ("http", "https") or not parts.netloc:
        raise NotebookError(f"'{url}' is not an http(s) URL.")
    return url


def clean_steps(steps: Any) -> list[dict]:
    if not isinstance(steps, list) or not steps:
        raise NotebookError("steps must be a non-empty list.")
    if len(steps) > MAX_STEPS:
        raise NotebookError(f"{len(steps)} steps is too many. The limit is {MAX_STEPS}.")
    out = []
    for n, step in enumerate(steps, 1):
        if isinstance(step, str):
            step = {"do": step}
        if not isinstance(step, dict):
            raise NotebookError(f"step {n} must be text or an object with 'do' and 'done_when'.")
        item = {"do": clean_text(step.get("do"), f"step {n} 'do'", limit=400)}
        item["done_when"] = clean_text(
            step.get("done_when"), f"step {n} 'done_when'", required=False, limit=300
        ) or ""
        origin = step.get("done_when_from") or "team"
        if origin not in DONE_WHEN_FROM:
            raise NotebookError(f"step {n} done_when_from must be one of: {', '.join(DONE_WHEN_FROM)}.")
        item["done_when_from"] = origin
        if step.get("evidence"):
            item["evidence"] = [str(e)[:80] for e in list(step["evidence"])[:40]]
        out.append(item)
    return out


def clean_card(card: Any) -> dict:
    if not isinstance(card, dict):
        raise NotebookError("card must be an object.")
    source_type = (card.get("source_type") or "user").strip().lower()
    if source_type not in SOURCE_TYPES:
        raise NotebookError(f"source_type must be one of: {', '.join(SOURCE_TYPES)}.")
    tags = card.get("tags") or []
    if isinstance(tags, str):
        tags = tags.split(",")
    if not isinstance(tags, (list, tuple, set)):
        raise NotebookError("tags must be a list of words.")
    citation = card.get("citation") or {}
    if not isinstance(citation, dict):
        raise NotebookError("citation must be an object with 'title' and 'url'.")
    title = card.get("citation_title") or citation.get("title")
    url = card.get("citation_url") or citation.get("url")
    out = {
        "name": clean_line(card.get("name"), "name", limit=120),
        "purpose": clean_line(card.get("purpose"), "purpose", limit=300),
        "when_to_use": clean_line(card.get("when_to_use"), "when_to_use", limit=500),
        "steps": clean_steps(card.get("steps")),
        "source_type": source_type,
        "tags": sorted({slugify(str(t)) for t in tags if slugify(str(t))})[:12],
        "citation_title": clean_line(title, "citation title", required=False, limit=300),
        "citation_url": clean_url(url) if url else None,
    }
    if source_type == "research" and not (out["citation_title"] and out["citation_url"]):
        raise NotebookError("a research workflow needs a citation title and URL.")
    return out


def needs_rewrite(version: dict) -> bool:
    """A draft taken from a web page is the page's words, about the page's situation, not steps the user wrote."""
    return version["state"] == "pending" and "from-url" in version["tags"]


class Workflows:
    def __init__(self, nb: Notebook):
        self.nb = nb

    # -- reading ----------------------------------------------------------

    def _rows(self) -> tuple[list[dict], list[dict]]:
        with self.nb.read() as conn:
            versions = [dict(r) for r in conn.execute("SELECT * FROM workflow_versions ORDER BY row_id")]
            events = [dict(r) for r in conn.execute("SELECT * FROM workflow_events ORDER BY row_id")]
        for v in versions:
            for field in ("steps", "tags", "evidence"):
                v[field] = json.loads(v[field]) if v[field] else []
        return versions, events

    def _assemble(self, versions: list[dict], events: list[dict]) -> dict[str, dict]:
        cards: dict[str, dict] = {}
        for v in versions:
            card = cards.setdefault(v["workflow_id"], {"versions": [], "state": "pending", "current": 1})
            card["versions"].append({**v, "state": "pending"})
        for e in events:
            card = cards.get(e["workflow_id"])
            if not card:
                continue
            match = next((v for v in card["versions"] if v["version"] == e["version"]), None)
            if e["action"] == "approve":
                card["state"], card["current"] = "active", e["version"]
                if match:
                    match["state"] = "active"
            elif e["action"] == "set_current":
                card["current"] = e["version"]
            elif e["action"] in ("discard", "replace"):
                if match:
                    match["state"] = "replaced" if e["action"] == "replace" else "discarded"
                if not any(v["state"] == "active" for v in card["versions"]):
                    card["state"] = "discarded"
        out = {}
        for wid, card in cards.items():
            current = next(v for v in card["versions"] if v["version"] == card["current"])
            waiting = [v for v in card["versions"] if v["state"] == "pending"]
            out[wid] = {
                **current,
                "state": "pending" if card["state"] != "active" and waiting else card["state"],
                "versions": card["versions"],
                "pending_versions": [v["version"] for v in waiting],
                "latest": card["versions"][-1]["version"],
            }
        return out

    def all(self) -> list[dict]:
        cards = self._assemble(*self._rows())
        for card in cards.values():
            card["projects"] = []
        for project_id, wid in self._on_pairs():
            if wid in cards:
                cards[wid]["projects"].append(project_id)
        return sorted(cards.values(), key=lambda c: c["name"].lower())

    def list(self, filter: str | None = None, *, states: tuple[str, ...] = ("active",)) -> list[dict]:
        cards = [c for c in self.all() if c["state"] in states]
        if filter:
            words = filter.lower().split()
            cards = [
                c for c in cards
                if all(w in " ".join([c["name"], c["purpose"], c["when_to_use"], c["source_type"],
                                      *c["tags"]]).lower() for w in words)
            ]
        return cards

    def get(self, workflow_id: str) -> dict:
        wanted = clean_text(workflow_id, "workflow id", limit=120)
        cards = {c["workflow_id"]: c for c in self.all()}
        if wanted in cards:
            return cards[wanted]
        for card in cards.values():
            if card["name"].lower() == wanted.lower():
                return card
        raise NotebookError(f"no workflow '{wanted}'. Call list_workflows to see ids.")

    def version(self, workflow_id: str, version: int) -> dict:
        card = self.get(workflow_id)
        for v in card["versions"]:
            if v["version"] == int(version):
                return v
        raise NotebookError(f"workflow '{workflow_id}' has no version {version}.")

    def pending(self) -> list[dict]:
        """Every version waiting for the user, including new versions of active cards."""
        out = []
        for card in self.all():
            for v in card["versions"]:
                if v["state"] == "pending":
                    out.append({**v, "card_state": card["state"], "current": card["version"]})
        return out

    # -- writing ----------------------------------------------------------

    def _add_version(self, card: dict, *, workflow_id: str | None, parent: str | None, source: str,
                     via: str, origin_project: str | None, evidence: list | None,
                     events: tuple[str, ...], actor: str, latest: int | None = None, replaces: dict | None = None,
                     only_new: bool = False) -> tuple[str, int]:
        source, via = clean_source(source), clean_via(via)
        with self.nb.tx() as conn:  # every check and every write of one save, under one lock
            if only_new and conn.execute("SELECT 1 FROM workflow_versions WHERE workflow_id=?", (workflow_id,)).fetchone():
                return workflow_id, 0
            if replaces:
                if latest is not None and latest != conn.execute("SELECT MAX(version) AS v FROM workflow_versions WHERE workflow_id=?",
                                                                 (replaces["workflow_id"],)).fetchone()["v"]:
                    raise NotebookError("this workflow changed after the page was loaded. Look at it again.")
                if replaces["state"] == "pending":
                    self._claim(conn, replaces)
                    if workflow_id is not None:
                        self._event(conn, replaces["workflow_id"], replaces["version"], "replace", actor)
            if workflow_id is None:
                base = slugify(card["name"])[:50] or "workflow"
                workflow_id, n = base, 2
                while conn.execute("SELECT 1 FROM workflow_versions WHERE workflow_id=?",
                                   (workflow_id,)).fetchone():
                    workflow_id, n = f"{base}-{n}", n + 1
                version = 1
            else:
                row = conn.execute("SELECT MAX(version) AS v FROM workflow_versions WHERE workflow_id=?",
                                   (workflow_id,)).fetchone()
                version = (row["v"] or 0) + 1
            conn.execute(
                "INSERT INTO workflow_versions(workflow_id,version,parent,name,purpose,when_to_use,"
                "steps,source_type,citation_title,citation_url,tags,origin_project,evidence,source,"
                "via,created_at) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
                (workflow_id, version, parent, card["name"], card["purpose"], card["when_to_use"],
                 json.dumps(card["steps"]), card["source_type"], card["citation_title"],
                 card["citation_url"], json.dumps(card["tags"]), origin_project,
                 json.dumps(evidence) if evidence else None, source, via, now()),
            )
            for action in events:
                self._event(conn, workflow_id, version, action, actor)
        self.nb.sync_mirror(workflow_id=workflow_id)
        return workflow_id, version

    @staticmethod
    def _event(conn, workflow_id: str, version: int, action: str, actor: str) -> None:
        conn.execute(
            "INSERT INTO workflow_events(workflow_id,version,action,actor,created_at) VALUES (?,?,?,?,?)",
            (workflow_id, version, action, actor, now()),
        )

    def save_pending(self, card: Any, *, source: str, via: str, workflow_id: str | None = None,
                     origin_project: str | None = None, evidence: list | None = None) -> dict:
        """Save a draft. With `workflow_id`, it waits as a new version of that card."""
        clean = clean_card(card)
        parent = None
        if workflow_id:
            base = self.get(workflow_id)
            workflow_id, parent = base["workflow_id"], f"{base['workflow_id']}@{base['version']}"
        if origin_project:
            origin_project = self.nb.resolve_project(origin_project)
        wid, version = self._add_version(
            clean, workflow_id=workflow_id, parent=parent, source=source, via=via,
            origin_project=origin_project, evidence=evidence, events=(), actor=via)
        return self.version(wid, version)

    def save_approved(self, card: Any, *, source: str = "user", via: str = "app",
                      workflow_id: str | None = None, only_new: bool = False) -> dict:
        """A card the user wrote or the seed library ships. Not reachable over MCP."""
        wid, _ = self._add_version(
            clean_card(card), workflow_id=workflow_id, parent=None, source=source, via=via,
            origin_project=None, evidence=None, events=("approve",), actor="user", only_new=only_new)
        return self.get(wid)

    @staticmethod
    def _claim(conn, target: dict) -> None:
        """A draft is decided once, even when two tabs decide at the same moment."""
        row = conn.execute("SELECT action FROM workflow_events WHERE workflow_id=? AND version=? AND action IN "
                           "('approve','discard','replace') LIMIT 1", (target["workflow_id"], target["version"])).fetchone()
        if row:
            raise NotebookError(f"version {target['version']} is already "
                                f"{'active' if row['action'] == 'approve' else 'discarded' if row['action'] == 'discard' else 'replaced'}.")

    def approve(self, workflow_id: str, version: int, *, actor: str = "user") -> dict:
        target = self.version(workflow_id, version)
        if needs_rewrite(target):
            raise NotebookError("these steps are copied from a web page. Edit them, then save.")
        with self.nb.tx() as conn:
            self._claim(conn, target)
            self._event(conn, target["workflow_id"], target["version"], "approve", actor)
        self.nb.sync_mirror(workflow_id=target["workflow_id"])
        if target["source_type"] == "learned" and target["origin_project"]:
            self.activate(target["origin_project"], target["workflow_id"], True, source="user", via="app")
        return self.get(workflow_id)

    def discard(self, workflow_id: str, version: int, *, actor: str = "user", replaced: bool = False) -> None:
        target = self.version(workflow_id, version)
        with self.nb.tx() as conn:
            self._claim(conn, target)
            self._event(conn, target["workflow_id"], target["version"], "replace" if replaced else "discard", actor)
        self.nb.sync_mirror(workflow_id=target["workflow_id"])

    def tweak(self, workflow_id: str, card: Any, *, from_version: int | None = None,
              fork: bool = False, origin_project: str | None = None, latest: int | None = None) -> dict:
        """The user's own edit. A new version of the card, or a new card when `fork` is set. `latest` is the newest
        version the page knew of: if there is a newer one, or the draft was decided elsewhere, refuse."""
        base = self.version(workflow_id, from_version or self.get(workflow_id)["version"])
        if latest is not None and base["state"] in ("discarded", "replaced"):
            raise NotebookError("this workflow changed after the page was loaded. Look at it again.")
        if needs_rewrite(base):
            copied = {" ".join(re.findall(r"\w+", s["do"].lower())) for s in base["steps"]}
            kept = [s for s in clean_steps(card.get("steps")) if " ".join(re.findall(r"\w+", s["do"].lower())) in copied and len(s["do"]) > 40]  # a short phrase is nobody's sentence
            if kept:
                raise NotebookError(f"put this step in your own words: {kept[0]['do'][:80]}")
        clean = clean_card({
            "citation_title": base["citation_title"], "citation_url": base["citation_url"],
            "source_type": base["source_type"], "tags": base["tags"], **card})
        parent = f"{base['workflow_id']}@{base['version']}"
        origin = origin_project or base["origin_project"]
        was_pending = base["state"] == "pending"
        wid, version = self._add_version(
            clean, workflow_id=None if fork else base["workflow_id"], parent=parent, source="user",
            via="app", origin_project=origin, evidence=base["evidence"], events=("approve",),
            actor="user", latest=latest, replaces=base)
        if was_pending and not fork and clean["source_type"] == "learned" and origin:
            self.activate(origin, wid, True, source="user", via="app")  # an edit of one that is off leaves it off
        return self.get(wid)

    def set_current(self, workflow_id: str, version: int, *, actor: str = "user") -> dict:
        target = self.version(workflow_id, version)
        if target["state"] != "active":
            raise NotebookError(f"version {version} is {target['state']}. Approve it first.")
        with self.nb.tx() as conn:
            self._event(conn, target["workflow_id"], target["version"], "set_current", actor)
        self.nb.sync_mirror(workflow_id=target["workflow_id"])
        return self.get(workflow_id)

    # -- activation -------------------------------------------------------

    def _on_pairs(self) -> list[tuple[str, str]]:
        with self.nb.read() as conn:
            rows = conn.execute(
                "SELECT project_id, workflow_id, is_on FROM activation_events a WHERE row_id="
                "(SELECT MAX(row_id) FROM activation_events WHERE project_id=a.project_id "
                "AND workflow_id=a.workflow_id) ORDER BY row_id").fetchall()
        return [(r["project_id"], r["workflow_id"]) for r in rows if r["is_on"]]

    def activate(self, project: str, workflow_id: str, on: bool, *, source: str, via: str, by_ai: bool = False) -> dict:
        """`by_ai` is set by the MCP server, not read from a name: an AI may switch an approved workflow on,
        and may not undo what the user chose."""
        project_id = self.nb.resolve_project(project)
        card = self.get(workflow_id)
        if by_ai and not on:
            raise NotebookError("only the user can switch a workflow off, in the notebook app. Nothing changed.")
        if card["state"] != "active":
            raise NotebookError(
                f"workflow '{card['workflow_id']}' is {card['state']}. "
                "The user has to approve it in the notebook app before it can be switched on.")
        with self.nb.tx() as conn:
            last = conn.execute("SELECT is_on FROM activation_events WHERE project_id=? AND workflow_id=? ORDER BY row_id DESC LIMIT 1",
                                (project_id, card["workflow_id"])).fetchone()
            if by_ai and last and not last["is_on"]:  # only the user can have switched it off
                raise NotebookError("the user switched this workflow off. They can switch it back on in the notebook app.")
            conn.execute(
                "INSERT INTO activation_events(project_id,workflow_id,is_on,source,via,created_at) "
                "VALUES (?,?,?,?,?,?)",
                (project_id, card["workflow_id"], int(bool(on)), clean_source(source), clean_via(via), now()))
        self.nb.sync_mirror(project_id)
        return {"project": project_id, "workflow": card["workflow_id"], "on": bool(on)}

    def active_for(self, project: str) -> list[dict]:
        project_id = self.nb.resolve_project(project)
        on = [wid for pid, wid in self._on_pairs() if pid == project_id]
        cards = {c["workflow_id"]: c for c in self.all() if c["state"] == "active"}
        return [cards[w] for w in on if w in cards]

    # -- diff -------------------------------------------------------------

    def diff(self, workflow_id: str, old: int, new: int) -> list[dict]:
        """Side-by-side rows. Steps are matched by wording, so a moved number is not a change."""
        a, b = self.version(workflow_id, old), self.version(workflow_id, new)
        rows = []
        for label, field in (("Name", "name"), ("Purpose", "purpose"), ("Use when", "when_to_use"), ("Tags", "tags")):
            x, y = (", ".join(v) if isinstance(v, list) else v for v in (a[field], b[field]))
            if x != y:
                rows.append({"label": label, "op": "change", "old": x, "new": y, "old_done": "", "new_done": ""})
        for i, j in _align(a["steps"], b["steps"]):
            x = a["steps"][i] if i is not None else None
            y = b["steps"][j] if j is not None else None
            same = x and y and (x["do"], x["done_when"]) == (y["do"], y["done_when"])
            rows.append({
                "label": f"Step {j + 1 if j is not None else i + 1}",
                "op": "same" if same else "change" if x and y else "add" if y else "del",
                "old": x["do"] if x else "", "new": y["do"] if y else "",
                "old_done": x["done_when"] if x else "", "new_done": y["done_when"] if y else "",
                "old_n": i + 1 if i is not None else None, "new_n": j + 1 if j is not None else None})
        return rows


def _align(old: list[dict], new: list[dict]) -> list[tuple[int | None, int | None]]:
    """Pair up steps in order, choosing the pairing with the most similar wording overall."""
    def words(text: str) -> set[str]:
        return {w.strip(".,;:()'") for w in text.lower().split()} - {"a", "an", "the", "it", "to", "and", "of", "in"}

    def score(x: dict, y: dict) -> float:
        wx, wy = words(x["do"]), words(y["do"])
        overlap = len(wx & wy) / max(1, min(len(wx), len(wy)))
        base = max(difflib.SequenceMatcher(None, x["do"].lower(), y["do"].lower()).ratio(), overlap * 0.9)
        same_check = bool(x["done_when"]) and x["done_when"].lower() == y["done_when"].lower()
        return base + (0.4 if same_check else 0.0)

    n, m = len(old), len(new)
    best = [[0.0] * (m + 1) for _ in range(n + 1)]
    for i in range(n - 1, -1, -1):
        for j in range(m - 1, -1, -1):
            sim = score(old[i], new[j])
            pair = sim + best[i + 1][j + 1] if sim >= 0.45 else -1
            best[i][j] = max(pair, best[i + 1][j], best[i][j + 1])
    out, i, j = [], 0, 0
    while i < n and j < m:
        sim = score(old[i], new[j])
        if sim >= 0.45 and best[i][j] == sim + best[i + 1][j + 1]:
            out.append((i, j))
            i, j = i + 1, j + 1
        elif best[i][j] == best[i + 1][j]:
            out.append((i, None))
            i += 1
        else:
            out.append((None, j))
            j += 1
    return out + [(k, None) for k in range(i, n)] + [(None, k) for k in range(j, m)]
