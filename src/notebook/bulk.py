"""Mass import: every project an AI knows about, in one go.

Two ways in, one result:
  a reply        one prompt to any AI, its answer pasted back. Works everywhere.
  Claude export  the ZIP from claude.ai. It lists projects and what Claude remembers about each.

Both become a list of projects with claims. Nothing is stored until the user picks projects, so
one they skip leaves no trace. What they pick goes through the ordinary import check, one import
per project, and waits for review like any other claim.

Reading is forgiving, because one bad line must not cost the other two hundred. But a repair only
ever makes a claim look weaker (an odd source becomes 'unknown', missing confidence becomes 'low'),
and anything dropped is counted and shown.
"""

from __future__ import annotations

import json
import re
import secrets
import threading
import zipfile
from collections import OrderedDict
from difflib import SequenceMatcher
from typing import Any, BinaryIO

import jsonschema

from .imports import AlreadyImported, Imports, _whole_characters, parse, schema
from .store import Notebook, NotebookError, clean_date, clean_line, clean_text, slugify

MAX_REPLY = 5_000_000
MAX_MEMBER = 30_000_000
MAX_PROJECTS = 100
MAX_FACTS = 200
MAX_MEMORY_CLAIMS = 80
AIS = ("chatgpt", "claude", "gemini", "codex", "other")
KINDS = ("summary", "goal", "status", "decision", "question", "person", "link", "deadline", "event", "note", "lesson")
EVIDENCE = ("user_said", "document", "conversation", "inferred", "unknown")


class Found:
    """What was read: projects with claims, and everything that did not make it."""

    def __init__(self, ai: str, how: str):
        self.ai, self.how = ai, how
        self.projects: list[dict] = []
        self.problems: list[str] = []
        self.left_out: list[str] = []
        self.cut_off = False

    def add(self, name: Any, facts: list[dict], dropped: int = 0) -> None:
        try:
            name = clean_line(name, "name", limit=2000)[:120].strip()
        except NotebookError:
            name = ""
        if not slugify(name):
            self.problems.append("A project had no usable name, so it was skipped.")
            return
        mine = next((p for p in self.projects if slugify(p["name"]) == slugify(name)), None)
        if mine is None:
            mine = {"name": name, "facts": [], "dropped": 0}
            self.projects.append(mine)
        mine["dropped"] += dropped
        seen = {json.dumps(f, sort_keys=True) for f in mine["facts"]}
        for f in facts:
            if json.dumps(f, sort_keys=True) not in seen:
                seen.add(json.dumps(f, sort_keys=True))
                mine["facts"].append(f)

    def finish(self) -> "Found":
        for p in self.projects:
            if len(p["facts"]) > MAX_FACTS:
                p["dropped"] += len(p["facts"]) - MAX_FACTS
                p["facts"] = p["facts"][:MAX_FACTS]
            if p["dropped"]:
                self.problems.append(f"{p['name']}: {p['dropped']} claim{'s' if p['dropped'] != 1 else ''} could not be used.")
        empty = [p["name"] for p in self.projects if not p["facts"]]
        self.projects = [p for p in self.projects if p["facts"]]
        if empty:
            self.problems.append(f"Nothing was known about: {', '.join(empty[:20])}{' and more' if len(empty) > 20 else ''}.")
        if len(self.projects) > MAX_PROJECTS:
            self.problems.append(f"Only the first {MAX_PROJECTS} of {len(self.projects)} projects are shown.")
            self.projects = self.projects[:MAX_PROJECTS]
        have = {slugify(p["name"]) for p in self.projects}
        self.left_out = [n for n in dict.fromkeys(self.left_out) if slugify(n) not in have]
        return self


# -- a reply from any AI --------------------------------------------------------


def _fact(raw: Any) -> dict | None:
    """One claim in the export format, or None. Repairs only ever weaken it."""
    if not isinstance(raw, dict) or not isinstance(raw.get("text"), str):
        return None
    kind = str(raw.get("kind", "")).strip().lower()
    sure = str(raw.get("confidence", "")).strip().lower()
    fact: dict = {"kind": kind if kind in KINDS else "note", "text": raw["text"].strip(),
                  "confidence": sure if sure in ("high", "medium", "low") else "low"}
    for name in ("key", "why"):
        if isinstance(raw.get(name), str) and raw[name].strip():
            fact[name] = raw[name].strip()
    if len(fact.get("key", "")) > 80:
        del fact["key"]
    when = raw.get("date")
    if isinstance(when, str) and when.strip():
        try:
            fact["date"] = clean_date(when.strip()[:16])
        except NotebookError:  # keep 'spring 2027' as words, not as a date we made up
            if when.strip() not in fact["text"]:
                fact["text"] += f" ({when.strip()[:60]})"
    ev = raw.get("evidence")
    if isinstance(ev, str) and ev.strip():
        ev = {"type": "unknown", "detail": ev}
    if isinstance(ev, dict):
        etype = str(ev.get("type", "")).strip().lower()
        fact["evidence"] = {"type": etype if etype in EVIDENCE else "unknown"}
        if isinstance(ev.get("detail"), str) and ev["detail"].strip():
            fact["evidence"]["detail"] = ev["detail"].strip()[:500]
    try:
        clean_text(fact["text"], "text", limit=2000)
        clean_text(fact.get("why"), "why", required=False, limit=2000)
        if "key" in fact and not clean_line(fact["key"], "key", required=False, limit=80):
            del fact["key"]
    except NotebookError:
        return None
    checker = jsonschema.Draft202012Validator(schema()["properties"]["facts"]["items"])
    return fact if checker.is_valid(fact) else None


def _facts(raw: Any) -> tuple[list[dict], int]:
    rows = raw if isinstance(raw, list) else []
    good = [f for f in map(_fact, rows) if f]
    return good, len(rows) - len(good)


_PROJECTS = re.compile(r'"projects"\s*:\s*\[\s*')
_NAME = re.compile(r'"(?:name|project)"\s*:\s*"((?:[^"\\]|\\.){1,200})"')


def _salvage(text: str, start: int, found: Found) -> int:
    """A reply that stops mid-sentence still holds the projects before the break. Returns where reading stopped."""
    decoder = json.JSONDecoder()
    head = _PROJECTS.search(text, start)
    if not head:
        return start + 1
    pos, got = head.end(), 0
    while True:
        while pos < len(text) and text[pos] in " \t\r\n,":
            pos += 1
        try:
            item, pos = decoder.raw_decode(text, pos)
        except (json.JSONDecodeError, RecursionError):
            break
        if isinstance(item, dict):
            found.add(item.get("name") or item.get("project"), *_facts(item.get("facts")))
            got += 1
    if text[pos : pos + 1] == "{":
        found.cut_off = True
        name = _NAME.search(text, pos)
        if name and name.start() - pos < 40:
            found.left_out.append(name[1])
    elif text[pos : pos + 1] != "]":
        found.cut_off = True
    return max(pos, start + 1) if got or found.cut_off else start + 1


def read_reply(text: str, ai: str = "other") -> Found:
    """Everything in a pasted reply that looks like our format, in one piece or several."""
    if not isinstance(text, str) or not text.strip():
        raise NotebookError("paste what the AI replied, or choose a file.")
    if len(text) > MAX_REPLY:
        raise NotebookError("the reply is larger than 5 MB.")
    found = _read_objects(text, ai)
    if not found.projects and not found.problems:  # a stray comma before a bracket is the usual slip
        found = _read_objects(re.sub(r",(\s*[}\]])", r"\1", text), ai)
    if not found.projects and not found.problems:
        raise NotebookError("no projects found in that. Paste the AI's whole reply, from the first { to the last }.")
    return found.finish()


def _read_objects(text: str, ai: str) -> Found:
    decoder, found, pos, failures = json.JSONDecoder(), Found(ai, "reply"), 0, 0
    while (pos := text.find("{", pos)) >= 0 and failures < 200:
        try:
            obj, end = decoder.raw_decode(text, pos)
        except (json.JSONDecodeError, RecursionError):
            failures += 1
            pos = _salvage(text, pos, found)
            continue
        pos = end
        if not isinstance(obj, dict):
            continue
        obj = _whole_characters(obj)
        if isinstance(obj.get("projects"), list):
            for item in obj["projects"]:
                if isinstance(item, dict):
                    found.add(item.get("name") or item.get("project"), *_facts(item.get("facts")))
            if isinstance(obj.get("not_included"), list):
                found.left_out += [n.strip()[:120] for n in obj["not_included"] if isinstance(n, str) and n.strip()][:100]
        elif isinstance(obj.get("facts"), list) and obj.get("project"):
            found.add(obj["project"], *_facts(obj["facts"]))
        else:
            continue
        said = str(obj.get("ai", "")).lower()
        if said in AIS and said != "other":
            found.ai = said
    return found


# -- Claude's own data export -----------------------------------------------------

# heading words in Claude's project memory -> what kind of claim the lines under it are
_HEADINGS = (("decision", "decision"), ("learning", "lesson"), ("lesson", "lesson"), ("principle", "lesson"),
             ("horizon", "goal"), ("next", "goal"), ("goal", "goal"), ("upcoming", "goal"),
             ("people", "person"), ("team", "person"), ("question", "question"),
             ("state", "status"), ("status", "status"), ("purpose", "summary"), ("overview", "summary"))
_HEADING = re.compile(r"^\s*(?:#{1,6}\s+(?P<a>.+?)|\*\*(?P<b>[^*]+?)\*\*:?)\s*#*\s*$")
_BULLET = re.compile(r"^\s*(?:[-*•]|\d{1,2}[.)])\s+")
_SENTENCE = re.compile(r"(?<=[.!?])[\"')\]]?\s+(?=[A-Z0-9\"'(])")
_ABBREV = re.compile(r"(?:\b(?:e\.g|i\.e|etc|vs|Dr|Mr|Mrs|Ms|Prof|St|No|Inc|approx|[A-Z])\.)$")


def sentences(text: str) -> list[str]:
    out: list[str] = []
    for part in _SENTENCE.split(" ".join(text.split())):
        if out and (_ABBREV.search(out[-1]) or len(out[-1]) < 15):
            out[-1] += " " + part
        elif part.strip():
            out.append(part.strip())
    return out


def memory_claims(text: str) -> list[dict]:
    """Claude keeps one block of prose per project, under headings. One claim per sentence or bullet."""
    blocks: list[tuple[str, str]] = []
    heading, para = "", []

    def flush():
        if para:
            blocks.append((heading, " ".join(para)))
            para.clear()

    for line in text.replace("\r", "").split("\n"):
        head = _HEADING.match(line)
        if head:
            flush()
            heading = (head["a"] or head["b"]).strip(" *:")
        elif not line.strip():
            flush()
        elif _BULLET.match(line):
            flush()
            para.append(_BULLET.sub("", line).strip())
        else:
            para.append(line.strip())
    flush()
    out, singles = [], set()
    for heading, body in blocks:
        kind = next((k for word, k in _HEADINGS if word in heading.lower()), "note")
        for s in sentences(body.replace("**", "").replace("`", "")):
            this = kind
            if kind in ("summary", "status"):  # a project has one of each, so the first sentence is it
                this = "note" if kind in singles else kind
                singles.add(kind)
            detail = "Claude's memory of this project" + (f", under '{heading[:80]}'" if heading else "")
            out.append({"kind": this, "text": s[:2000], "confidence": "medium",
                        "evidence": {"type": "conversation", "detail": detail}})
    return out


def _project_claims(p: dict, memory: str) -> tuple[list[dict], int]:
    facts: list[dict] = []
    description = p.get("description") if isinstance(p.get("description"), str) else ""
    instructions = p.get("prompt_template") if isinstance(p.get("prompt_template"), str) else ""
    if description.strip():
        facts.append({"kind": "summary", "text": description.strip()[:2000], "confidence": "high",
                      "evidence": {"type": "user_said", "detail": "the project description in your Claude export"}})
    for part in _chunks(instructions):
        facts.append({"kind": "note", "text": part, "confidence": "high", "key": None,
                      "evidence": {"type": "user_said", "detail": "the project instructions in your Claude export"}})
    docs = [d.get("filename") for d in p.get("docs") or [] if isinstance(d, dict) and isinstance(d.get("filename"), str)]
    if docs:
        names = ", ".join(" ".join(d.split())[:80] for d in docs[:20])
        more = f", and {len(docs) - 20} more" if len(docs) > 20 else ""
        facts.append({"kind": "note", "text": f"Files in the Claude project: {names}{more}", "confidence": "high",
                      "evidence": {"type": "document", "detail": "the project file list in your Claude export"}})
    claims = memory_claims(memory)
    if any(f["kind"] == "summary" for f in facts):
        claims = [{**c, "kind": "note"} if c["kind"] == "summary" else c for c in claims]
    cut = max(0, len(claims) - MAX_MEMORY_CLAIMS)
    return facts + claims[:MAX_MEMORY_CLAIMS], cut


def _chunks(text: str, limit: int = 1800) -> list[str]:
    """Long instructions become a few notes, split at blank lines."""
    out: list[str] = []
    for para in re.split(r"\n\s*\n", text.replace("\r", "").strip()):
        para = para.strip()
        while para:
            piece, para = para[:limit], para[limit:]
            if out and len(out[-1]) + len(piece) + 2 <= limit:
                out[-1] += "\n\n" + piece
            else:
                out.append(piece)
    return out


def _is_projects(data: Any) -> bool:
    return isinstance(data, list) and bool(data) and all(isinstance(p, dict) for p in data) and any(
        "name" in p and ("prompt_template" in p or "docs" in p or "is_starter_project" in p) for p in data)


def _is_memories(data: Any) -> bool:
    rows = data if isinstance(data, list) else [data]
    return any(isinstance(r, dict) and ("project_memories" in r or "conversations_memory" in r) for r in rows)


def _claude(projects: list[dict], memories: list[dict], notes: list[str]) -> Found:
    found = Found("claude", "claude-export")
    found.problems += notes
    texts: dict[str, str] = {}
    for m in memories:
        kept = m.get("project_memories")
        if isinstance(kept, dict):
            texts.update({str(k): v for k, v in kept.items() if isinstance(v, str)})
    used = set()
    for p in projects:
        if p.get("is_starter_project"):
            continue
        uid = str(p.get("uuid", ""))
        used.add(uid)
        facts, cut = _project_claims(p, texts.get(uid, ""))
        good = [f for f in map(_fact, facts) if f]
        found.add(p.get("name"), good, cut + len(facts) - len(good))
    orphans = len([k for k in texts if k not in used])
    if orphans:
        found.problems.append(f"Claude remembers {orphans} project{'s' if orphans != 1 else ''} that the export does not name, so those were skipped.")
    if not texts:
        found.problems.append("The export holds no project memory, so only descriptions, instructions and file names were read.")
    return found


def _load(blob: bytes, name: str) -> Any:
    try:
        return _whole_characters(json.loads(blob.decode("utf-8-sig")))
    except (UnicodeDecodeError, json.JSONDecodeError, RecursionError) as exc:
        raise NotebookError(f"{name} is not readable JSON.") from exc


def _from_zip(fh: BinaryIO, projects: list, memories: list, notes: list[str]) -> None:
    try:
        with zipfile.ZipFile(fh) as zf:
            names = {i.filename.rsplit("/", 1)[-1]: i for i in zf.infolist() if not i.is_dir()}
            wanted = [i for i in zf.infolist() if not i.is_dir() and (
                i.filename.rsplit("/", 1)[-1] in ("projects.json", "memories.json")
                or re.search(r"(?:^|/)projects/[^/]+\.json$", i.filename))]
            if not wanted:
                if any(n.startswith("conversations") for n in names) or "chat.html" in names:
                    raise NotebookError("this export has chats but no projects in it. ChatGPT's export reportedly leaves out which chat belongs "
                                        "to which project. Use the prompt instead.")
                raise NotebookError("this ZIP has no projects.json in it. Choose the ZIP from claude.ai, or use the prompt.")
            for info in wanted[:2000]:
                with zf.open(info) as member:  # read one member into memory, never unpack to disk
                    blob = member.read(MAX_MEMBER + 1)
                if len(blob) > MAX_MEMBER:
                    notes.append(f"{info.filename[:80]} is larger than 30 MB, so it was skipped.")
                    continue
                _sort_json(_load(blob, info.filename[:80]), info.filename[:80], projects, memories, notes)
    except (zipfile.BadZipFile, zipfile.LargeZipFile, RuntimeError, NotImplementedError, EOFError, OSError, ValueError) as exc:
        if isinstance(exc, NotebookError):
            raise
        raise NotebookError("the ZIP could not be opened. Download it again, or choose projects.json and memories.json from inside it.") from exc


def _sort_json(data: Any, name: str, projects: list, memories: list, notes: list[str]) -> bool:
    if _is_memories(data):
        memories += [r for r in (data if isinstance(data, list) else [data]) if isinstance(r, dict)]
    elif _is_projects(data):
        projects += data
    elif isinstance(data, dict) and _is_projects([data]):
        projects.append(data)
    elif data == []:
        pass
    else:
        if "memor" in name or "projects" in name:
            notes.append(f"{name} is in a form this app does not know, so it was skipped.")
        return False
    return True


def read(files: list[tuple[str, BinaryIO]], pasted: str, ai: str) -> Found:
    """Files and pasted text together. Replies and export files can be mixed."""
    projects: list[dict] = []
    memories: list[dict] = []
    notes: list[str] = []
    replies = [pasted] if pasted and pasted.strip() else []
    exported = False
    for name, fh in files:
        if zipfile.is_zipfile(fh):
            fh.seek(0)
            _from_zip(fh, projects, memories, notes)
            exported = True
            continue
        fh.seek(0)
        blob = fh.read(MAX_MEMBER + 1)
        if len(blob) > MAX_MEMBER:
            raise NotebookError(f"{name[:80]} is larger than 30 MB.")
        text = blob.decode("utf-8-sig", errors="replace")
        try:
            data = json.loads(text)
        except (json.JSONDecodeError, RecursionError):
            data = None
        if isinstance(data, list) and data and _looks_like_chats(data):
            raise NotebookError(f"{name[:80]} holds chats, not projects. Use the prompt, or choose projects.json and memories.json.")
        if data is not None and _sort_json(_whole_characters(data), name[:80].lower(), projects, memories, notes):
            exported = True
        else:
            replies.append(text)
    found = None
    if exported:
        found = _claude(projects, memories, notes)
        if not projects and memories:
            raise NotebookError("memories.json does not hold project names. Choose projects.json as well.")
        if not replies:
            found.finish()
            if not found.projects:
                raise NotebookError("the export opened, but it has no projects in it. " + " ".join(found.problems[:2]))
            return found
    reply = read_reply("\n".join(replies), ai)
    if found:
        for p in found.projects:
            reply.add(p["name"], p["facts"], p["dropped"])
        reply.problems += found.problems
        return reply.finish()
    return reply


def _looks_like_chats(data: list) -> bool:
    first = data[0]
    return isinstance(first, dict) and ("chat_messages" in first or "mapping" in first)


# -- choosing, then importing ---------------------------------------------------------


def suggest(name: str, existing: list[dict]) -> tuple[str, bool]:
    """(project id, exact) for the project this probably is, or ('', False)."""
    slug = slugify(name)
    for p in existing:
        if slug == p["id"] or name.lower() == p["name"].lower():
            return p["id"], True
    words, best = set(slug.split("-")), (0.0, "")
    for p in existing:
        theirs = set(slugify(p["name"]).split("-"))
        shared = len(words & theirs)
        score = SequenceMatcher(None, slug, slugify(p["name"])).ratio()
        if shared >= 2:
            score = max(score, shared / min(len(words), len(theirs)) * 0.95)
        best = max(best, (score, p["id"]))
    return (best[1], False) if best[0] >= 0.8 else ("", False)


class Used(NotebookError):
    """This preview was already imported."""


class Staging:
    """Previews wait in memory, not in the notebook. A project you do not pick was never saved."""

    def __init__(self, keep: int = 5):
        self._items: OrderedDict[str, Found] = OrderedDict()
        self._used: set[str] = set()
        self._lock, self._keep = threading.Lock(), keep

    def put(self, found: Found) -> str:
        with self._lock:
            sid = secrets.token_hex(8)
            self._items[sid] = found
            while len(self._items) > self._keep:
                self._items.popitem(last=False)
            return sid

    def get(self, sid: str, *, take: bool = False) -> Found:
        """`take` works once, so a double click cannot import twice."""
        with self._lock:
            if sid in self._used:
                raise Used("you already imported these.")
            if sid not in self._items:
                raise NotebookError("that preview is gone, and nothing was imported from it. Paste the reply again.")
            if take:
                self._used.add(sid)
                return self._items.pop(sid)
            return self._items[sid]


def apply(nb: Notebook, imp: Imports, found: Found, picks: list[tuple[int, str, str]]) -> dict:
    """picks: (index, existing project id or '', name for a new one). One import per project."""
    out: dict = {"imports": [], "created": [], "already": [], "failed": []}
    for idx, target, name in picks:
        item = found.projects[idx]
        try:
            data = {"schema_version": "1.0", "ai": found.ai, "project": item["name"], "facts": item["facts"]}
            parse(data)  # before making a project for it, since projects are never deleted
            if target:
                pid = nb.resolve_project(target)
            else:
                try:
                    pid = nb.resolve_project(name)
                except NotebookError:
                    pid = nb.create_project(name)["id"]
                    out["created"].append(pid)
            r = imp.run(data, project=pid, via="app")
            out["imports"].append(r["import_id"])
        except AlreadyImported:
            out["already"].append(item["name"])
        except NotebookError as exc:
            out["failed"].append(f"{item['name']}: {exc}")
    return out

