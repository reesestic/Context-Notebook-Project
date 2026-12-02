"""The local web app. Server-rendered pages, one stylesheet, a little JavaScript."""

from __future__ import annotations

import hmac
import json
import re
import secrets
import sqlite3
from contextlib import asynccontextmanager
from datetime import date, datetime
from pathlib import Path
from urllib.parse import quote, unquote, urlsplit

from jinja2 import Environment, FileSystemLoader, select_autoescape
from markupsafe import Markup, escape
from starlette.applications import Starlette
from starlette.concurrency import run_in_threadpool
from starlette.middleware import Middleware
from starlette.requests import Request
from starlette.responses import HTMLResponse, JSONResponse, RedirectResponse, Response
from starlette.routing import Mount, Route
from starlette.staticfiles import StaticFiles

from .. import bulk
from .. import context as session_context
from .. import propose as proposals
from .. import seeds, urlfetch
from ..imports import AlreadyImported, Imports
from ..mcp_server import build_server
from ..store import KINDS, STATES, Notebook, NotebookError, clean_text, local_date, today, written
from ..workflows import Workflows, needs_rewrite
from .security import LocalOnly

HERE = Path(__file__).parent
ROOT = HERE.parents[2]
PROMPTS = ROOT / "prompts"

KIND_LABEL = {
    "summary": "Summary", "goal": "Goal", "status": "Status", "decision": "Decision", "question": "Open question",
    "person": "Person", "link": "Link", "deadline": "Deadline", "event": "Event", "note": "Note", "lesson": "Lesson",
}
PLURAL = {"summary": "summaries", "goal": "goals", "status": "statuses", "decision": "decisions", "question": "open questions",
          "person": "people", "link": "links", "deadline": "deadlines", "event": "events", "note": "notes", "lesson": "lessons"}
SOURCE_LABEL = {"user": "You", "claude": "Claude", "codex": "Codex", "chatgpt": "ChatGPT", "gemini": "Gemini",
                "import": "Import", "other": "Other"}

MAIN_AI = {"chatgpt": "ChatGPT", "claude": "Claude", "gemini": "Gemini", "other": "Another AI"}

FILTERS = ("decision", "deadline", "question", "goal", "event", "lesson", "note", "person", "link", "status", "summary")

# -- filters ------------------------------------------------------------------

_URL = re.compile(r"https?://[^\s<>\"']+")


def linkify(text: str) -> Markup:
    out, last = Markup(""), 0
    for m in _URL.finditer(text or ""):
        url = m.group().rstrip(".,;:)]")
        out += escape(text[last : m.start()])
        shown = re.sub(r"^https?://(www\.)?", "", url)
        shown = shown if len(shown) <= 48 else shown[:45] + "..."
        out += Markup('<a href="{}" target="_blank" rel="noopener noreferrer">{}</a>').format(url, shown)
        last = m.start() + len(url)
    return out + escape((text or "")[last:])


def day(value: str | None) -> str:
    if not value:
        return ""
    value = value if "Z" not in value else local_date(value)
    try:
        dt = datetime.fromisoformat(value)
    except ValueError:
        return value
    out = f"{dt:%b} {dt.day}"
    if dt.year != date.today().year:
        out += f", {dt.year}"
    if "T" in value:
        out += f", {dt.hour % 12 or 12}:{dt.minute:02d} {'AM' if dt.hour < 12 else 'PM'}"
    return out


def until(value: str | None) -> str:
    if not value:
        return ""
    days = (date.fromisoformat(value[:10]) - date.fromisoformat(today())).days
    if days == 0:
        return "today"
    if days == 1:
        return "tomorrow"
    if days > 1:
        return f"in {days} days"
    return "yesterday" if days == -1 else f"{-days} days ago"


def dayname(value: str) -> str:
    days = (date.fromisoformat(today()) - date.fromisoformat(value[:10])).days
    return {0: "Today", 1: "Yesterday"}.get(days) or day(value)


def ago(value: str) -> str:
    then = datetime.fromisoformat(value.replace("Z", "+00:00"))
    secs = (datetime.now(then.tzinfo) - then).total_seconds()
    if secs < 60:
        return "just now"
    for size, unit in ((86400, "day"), (3600, "hour"), (60, "minute")):
        if secs >= size:
            n = int(secs // size)
            return f"{n} {unit}{'s' if n > 1 else ''} ago"
    return "just now"


def clocktime(value: str) -> str:
    """The time in a date like 2026-12-03T14:00."""
    h, m = int(value[11:13]), value[14:16]
    return f"{h % 12 or 12}:{m} {'AM' if h < 12 else 'PM'}"


def clock(value: str) -> str:
    dt = datetime.fromisoformat(value.replace("Z", "+00:00")).astimezone()
    return f"{dt.hour % 12 or 12}:{dt.minute:02d} {'AM' if dt.hour < 12 else 'PM'}"


CHANNELS = {"app": "in the app", "cli": "from the command line", "import": "from an import", "seed": "",
            "claude-code": "through Claude Code", "codex-mcp-client": "through Codex", "url-import": "from a web page"}


def channel(entry: dict) -> str:
    return CHANNELS.get(entry["via"], f"through {entry['via']}")


def fresh(entry: dict, after: str = "") -> bool:
    """An AI or an import changed it in the last five minutes, and not as part of the demo's starting data."""
    then = datetime.fromisoformat(entry["created_at"].replace("Z", "+00:00"))
    return entry["via"] not in OURS and entry["created_at"] > after and (datetime.now(then.tzinfo) - then).total_seconds() < 300


def state_word(entry: dict) -> str:
    """'Done', 'Answered' or 'Removed', and by whom when that was not you."""
    if entry["state"] == "active":
        return ""
    word = "Removed" if entry["state"] == "retracted" else "Answered" if entry["kind"] == "question" else "Done"
    return word if entry["via"] in (*OURS, "import") else f"{word} by {writer({'via': entry['via'], 'source': entry['source']})[1]}"


def n_of(n: int, one: str, many: str = "") -> str:
    return f"{n} {one if n == 1 else many or one + 's'}"


def anyway(fact: dict) -> str:
    """The add form, filled with a claim that was not added. It stays the AI's claim unless the words are changed."""
    parts = [("kind", fact["kind"]), ("text", fact["text"]), ("date", fact["date"] or ""), ("why", fact["why"] or ""), ("fact", fact["id"])]
    return f"/p/{fact['project_id']}?" + "&".join(f"{k}={quote(v, safe='')}" for k, v in parts if v) + "#add"


def why_held(fact: dict) -> str:
    r = fact["reason"]
    return r[:1].upper() + r[1:] + "."


def versus(fact: dict) -> str:
    """Why two things are shown side by side, in two words."""
    r = fact["reason"]
    if fact.get("rival"):
        return "Two dates" if "date differs" in r else "Two answers" if fact["classification"] == "conflict" and "same thing" not in r else "Nearly the same"
    for needle, words in (("date differs", "Different date"), ("time differs", "Different time"), ("number differs", "Different number"),
                          ("link differs", "Different link"), ("name differs", "Different name"), ("direction", "Opposite direction"),
                          ("negated", "Opposite"), ("described differently", "Same person"), ("different person", "Different person"),
                          ("different choice", "Different choice"), ("same date", "Same date"), ("a different status", "Different status"),
                          ("a different summary", "Different summary"), ("current summary", "Another summary"), ("current status", "Another status")):
        if needle in r:
            return words
    return "Nearly the same" if fact["classification"] == "duplicate" else "Same subject"


def beside_label(fact: dict) -> str:
    """What the thing shown next to a held claim is to it."""
    if fact["peer"]:
        return f"{SOURCE_LABEL.get(fact['peer']['ai'], 'The AI')} {'also ' if fact['peer']['import_id'] == fact['import_id'] else ''}said"
    if fact["near"]:
        r = fact["reason"]
        return "Same day in your notebook" if "same day" in r else "Near this day in your notebook" if "different date" in r else \
            "Another day in your notebook" if "another day" in r else "Closest in your notebook"
    return "Already in your notebook"


WARNINGS = {"sent by a connected AI": "Sent by {by}, not by you.", "evidence is inferred": "{ai} guessed this.", "evidence is unknown": "{ai} does not know where this came from.",
            "no evidence given": "{ai} gave no source.", "evidence has no detail": "{ai} gave no source.", "low confidence": "{ai} is not sure.",
            "a deadline with no date": "No date.", "a date the notebook has not seen": "A date your notebook does not have.",
            "a number the notebook has not seen": "A number your notebook does not have.", "a link the notebook has not seen": "A link your notebook does not have.",
            "a name the notebook has not seen": "A name your notebook does not have."}


def sender(fact: dict) -> str:
    return writer({"via": fact["sent_by"], "source": "other"})[1] if fact.get("sent_by") else ""


def warning(fact: dict, ai: str) -> str:
    """The one thing that matters most about a claim that is held. The rest is under Details."""
    flag = next((f for f in WARNINGS if f in fact["flags"]), "")
    return WARNINGS[flag].format(ai=ai, by=sender(fact)) if flag else ""


def warnings(fact: dict, ai: str) -> list[str]:
    """The other warnings, for the fold. The first one is on the card already."""
    first = warning(fact, ai)
    return [w for w in dict.fromkeys(WARNINGS[f].format(ai=ai, by=sender(fact)) for f in fact["flags"] if f in WARNINGS) if w != first or fact.get("rival") or fact.get("matched")]


def source_line(fact: dict, ai: str) -> str:
    """Make it plain that the confidence is the other AI's claim, not ours."""
    sure = {"high": "says it is sure", "medium": "says it is fairly sure", "low": "says it is not sure"}[fact["confidence"]]
    ev = fact["evidence"] or {}
    kind = {"user_said": "you said it", "document": "a document", "conversation": "an earlier chat",
            "inferred": "it worked this out itself"}.get(ev.get("type"))
    if not kind:
        return f"{ai} {sure} and gave no source."
    detail = f' ("{ev["detail"]}")' if ev.get("detail") else ""
    return f"{ai} {sure}. Its source: {kind}{detail}."


OURS = ("app", "cli", "seed")


def writer(entry: dict) -> tuple[str, str]:
    """(style, label) of whoever did the writing. The channel decides, not the claim: an AI that says its words
    are the user's, or another AI's, still shows as itself."""
    via, source = entry.get("author_via") or entry["via"], entry.get("author") or entry["source"]
    if via in OURS or via == "import" or via in ("seed-library", "url-import"):
        return source, SOURCE_LABEL.get(source, source)
    for word in ("claude", "codex", "chatgpt", "gemini"):
        if word in via.lower():
            return word, SOURCE_LABEL[word]
    return "other", f"AI: {via[:20]}"


def hand(entry: dict) -> str:
    """The AI that did the writing, when the words are said to be the user's."""
    via, source = entry.get("author_via") or entry["via"], entry.get("author") or entry["source"]
    return writer(entry)[0] if source == "user" and via not in (*OURS, "import") else ""


def has_evidence(card: dict) -> bool:
    return any(s.get("evidence") for s in card["steps"])


def origin(card: dict) -> str:
    """A tweaked research card no longer says exactly what the paper says, so do not claim it does."""
    if card["source"] != "user" and card["via"] not in ("seed-library", "app", "seed") and not has_evidence(card):
        by = SOURCE_LABEL.get(card["source"], "an AI")
        return f"Drafted by {by}" + (", citing a source" if card["citation_url"] else "")
    if card["source_type"] == "research":
        return "Adapted from research" if card["parent"] else "From research"
    return {"learned": "Learned from your work", "user": "Written by you"}[card["source_type"]]


env = Environment(loader=FileSystemLoader(HERE / "templates"), autoescape=select_autoescape(), trim_blocks=True,
                  lstrip_blocks=True)
env.filters.update(hand=hand, writer=writer, clock=clock, clocktime=clocktime, channel=channel, fresh=fresh, state_word=state_word, versus=versus, beside_label=beside_label, why_held=why_held, warning=warning, warnings=warnings,
                   source_line=source_line, linkify=linkify, day=day, dayname=dayname, until=until, ago=ago)
env.globals.update(KIND_LABEL=KIND_LABEL, PLURAL=PLURAL, SOURCE_LABEL=SOURCE_LABEL, KINDS=KINDS,
                   today=today, origin=origin, n_of=n_of, needs_rewrite=needs_rewrite, anyway=anyway)


def create_app(nb: Notebook | None = None, *, with_mcp: bool = True) -> Starlette:
    nb = nb or Notebook()
    wf, imp, staging = Workflows(nb), Imports(nb), bulk.Staging()

    # -- helpers --------------------------------------------------------------

    secret = secrets.token_bytes(32)

    def signed(body: str) -> str:
        return hmac.new(secret, body.encode(), "sha256").hexdigest()

    def render(request: Request, template: str, status: int = 200, **data) -> HTMLResponse:
        waiting = len(imp.queue()) + len(wf.pending())
        flash, toast = request.cookies.get("flash"), {}
        if flash:
            mark, _, body = unquote(flash).partition(".")
            try:  # only what this app put there: any page on this computer can set a cookie
                toast = json.loads(body) if hmac.compare_digest(mark, signed(body)) else {}
            except ValueError:
                toast = {}
            toast = toast if isinstance(toast, dict) else {}
            if not (re.fullmatch(r"e_[0-9a-f]{8}", str(toast.get("undo", ""))) and toast.get("state") in STATES and isinstance(toast.get("shown"), int)):
                toast.pop("undo", None)
            if not str(toast.get("link", "")).startswith("/p/"):
                toast.pop("link", None)
        html = env.get_template(template).render(
            request=request, path=request.url.path, waiting=waiting, toast=toast,
            all_projects=nb.projects(), news=news, data_dir=str(nb.dir), is_demo=bool(seeded_at()), fresh_after=seeded_at(),
            **data)
        response = HTMLResponse(html, status_code=status)
        if flash:
            response.delete_cookie("flash")
        return response

    def news(project_id: str) -> int:
        """How many rows of the timeline are marked as just written by an AI or an import."""
        after = seeded_at()
        return sum(fresh(e, after) for e in nb.entries(project_id))

    def seeded_at() -> str:
        with nb.read() as conn:
            row = conn.execute("SELECT value FROM meta WHERE key='demo_seeded_at'").fetchone()
        return row["value"] if row else ""

    def go(url: str, message: str = "", kind: str = "ok", undo: tuple[str, str, int] | None = None, link: str = "") -> RedirectResponse:
        """`undo` is (entry id, the state to put it back to, the version it undoes), for the button in the toast."""
        response = RedirectResponse(url, status_code=303)
        if message:
            message = message[:1].upper() + message[1:]
            toast = {"kind": kind, "text": message[:400]} | ({"undo": undo[0], "state": undo[1], "shown": undo[2]} if undo else {}) | ({"link": link} if link and len(link) < 900 else {})
            body = json.dumps(toast)
            response.set_cookie("flash", quote(f"{signed(body)}.{body}", safe=""), httponly=True, samesite="strict", max_age=30)
        return response

    def back(request: Request, fallback: str = "/") -> str:
        """Return to the page the form was on, staying on this site."""
        parts = urlsplit(request.headers.get("referer", ""))
        if parts.netloc == request.headers.get("host") and parts.path.startswith("/") and not parts.path.startswith("//"):
            return parts.path + (f"?{parts.query}" if parts.query else "")
        return fallback

    def page(handler):
        async def endpoint(request: Request) -> Response:
            form = await request.form() if request.method == "POST" else None
            try:
                return await run_in_threadpool(handler, request, form)
            except AlreadyImported as exc:
                return go(f"/imports/{exc.import_id}", "You already imported this.")
            except bulk.Used:
                return go("/review", "You already imported these.")
            except (NotebookError, ValueError, sqlite3.OperationalError) as exc:
                message = str(exc) if isinstance(exc, NotebookError) else "The notebook is busy. Nothing was changed. Try again." \
                    if isinstance(exc, sqlite3.OperationalError) else "That did not work. Check what you typed."
                if request.method == "POST":
                    return go(back(request), message, "error")
                return render(request, "error.html", 404, message=message)
        return endpoint

    def text(form, name: str) -> str:
        value = form.get(name)
        return value.strip() if isinstance(value, str) else ""

    def the_version(form, name: str) -> int:
        """Which version the page showed. Missing is an error, never 'version 1'."""
        value = text(form, name)
        if not value.isdecimal():
            raise NotebookError("reload the page and choose again.")
        return int(value)

    # -- projects -------------------------------------------------------------

    def home(request, form):
        projects = nb.projects()
        for p in projects:
            p["waiting"] = len(imp.queue(p["id"]))
            wrote = [writer(e)[0] for e in nb.entries(p["id"], include_done=True)]
            p["writers"] = sorted(set(wrote), key=wrote.count, reverse=True)
        projects.sort(key=lambda p: p["next_deadline"] or "9999")  # what is due first, then what changed last
        return render(request, "projects.html", projects=projects)

    def project_create(request, form):
        p = nb.create_project(text(form, "name"), text(form, "summary"))
        return go(f"/p/{p['id']}", "Project created.")

    def project_page(request, form):
        p = nb.project(request.path_params["id"])
        live = nb.entries(p["id"])
        of = {k: [e for e in live if e["kind"] == k] for k in ("status", "deadline", "question")}
        of["deadline"].sort(key=lambda e: e["date"] or "9999")
        overdue = [e for e in of["deadline"] if e["date"] and e["date"][:10] < today()]
        of["deadline"] = [e for e in of["deadline"] if e not in overdue]
        active = wf.active_for(p["id"])
        on = {c["workflow_id"] for c in active}
        return render(request, "project.html", p=p, tab="overview", active=active, empty=not nb.entries(p["id"], include_done=True),
                      can_draft=len(proposals.history(nb, p["id"])) >= proposals.MIN_EVENTS,
                      current=next(iter(of["status"]), None),
                      deadlines=of["deadline"], overdue=len(overdue), questions=of["question"],
                      inactive=[c for c in wf.list() if c["workflow_id"] not in on],
                      learned_on=any(c["source_type"] == "learned" for c in active),
                      waiting_here=len(imp.queue(p["id"])),
                      proposals=[v for v in wf.pending() if v["origin_project"] == p["id"]])

    def project_timeline(request, form):
        """Everything in the project, each entry once, by the day its words were written. Older versions are in the entry."""
        p = nb.project(request.path_params["id"])
        rows = nb.entries(p["id"], include_done=True, include_retracted=True)
        have = {e["kind"] for e in rows}
        kind = request.query_params.get("kind", "")
        rows = [e for e in rows if kind in ("", e["kind"])]
        rows.sort(key=lambda e: (e.get("written_at") or e["created_at"], e["row_id"]), reverse=True)
        truncated, rows = len(rows) > 400, rows[:400]
        days: list[tuple[str, list]] = []
        for e in rows:
            d = local_date(e.get("written_at") or e["created_at"])
            if not days or days[-1][0] != d:
                days.append((d, []))
            days[-1][1].append(e)
        return render(request, "timeline.html", p=p, days=days, tab="timeline", truncated=truncated, shown=len(rows), kind=kind,
                      kinds=[k for k in FILTERS if k in have])

    def project_brief(request, form):
        p = nb.project(request.path_params["id"])
        return render(request, "brief.html", p=p, brief=session_context.build(nb, p["id"]), tab="brief")

    def project_imports(request, form):
        p = nb.project(request.path_params["id"])
        return render(request, "project_imports.html", p=p, imports=imp.imports(p["id"]), tab="imports")

    def when(form) -> str | None:
        """A date and maybe a time, from two pickers or one full date."""
        d, t = text(form, "date"), text(form, "time")
        return f"{d}T{t[:5]}" if d and t and "T" not in d else d or None

    def entry_add(request, form):
        pid = nb.resolve_project(request.path_params["id"])
        kind, body, why, at = text(form, "kind"), text(form, "text"), text(form, "why"), when(form)
        f = imp.fact(text(form, "fact")) if text(form, "fact") else None
        if f and (f["project_id"] != pid or not f["action"]):
            raise NotebookError("decide this one on the review page.")
        if kind == "deadline" and not at:
            raise NotebookError("A deadline needs a date.")
        if kind == "decision" and not why:
            raise NotebookError("Why is empty.")
        if f and (kind, clean_text(body, "text"), clean_text(why, "why", required=False), at) == (
                f["kind"], f["text"], f["why"], f["date"]):  # word for word the AI's claim, so it stays the AI's
            nb.add_entry(pid, kind, body, why=why or None, date=at, via="import", import_id=f["import_id"],
                         source=f["ai"] if f["ai"] in ("chatgpt", "claude", "gemini", "codex") else "import")
        elif kind == "decision":
            nb.record_decision(pid, body, why, date=at)
        else:
            nb.add_entry(pid, kind, body, why=why or None, date=at)
        return go(f"/p/{pid}" if kind in ("status", "question") else f"/p/{pid}/timeline", f"{KIND_LABEL.get(kind, 'Entry')} added.")

    def entry_page(request, form):
        history = nb.entry_history(request.path_params["id"])
        e = history[-1]
        fact = imp.origin(e["entry_id"]) if written(history)["via"] == "import" else None  # its source speaks for its words only
        for old, new in zip(history, history[1:]):  # ticking it off is not writing it again
            new["ticked"] = all(old[k] == new[k] for k in ("text", "why", "date"))
        return render(request, "entry.html", e=e, history=list(reversed(history)), p=nb.project(e["project_id"]), fact=fact)

    def entry_edit(request, form):
        eid = request.path_params["id"]
        changes = {n: text(form, n) or None for n in ("text", "why", "date", "state") if n in form}
        if "date" in changes:
            changes["date"] = when(form)
        before = nb.entry(eid)["state"]
        e = nb.edit_entry(eid, shown=the_version(form, "shown"), **changes)
        undo = (eid, before, e["version"]) if e["state"] != before and set(changes) == {"state"} else None
        if undo:
            said = {"done": "Answered." if e["kind"] == "question" else "Done.", "active": "Put back.", "retracted": "Removed."}[e["state"]]
            return go(back(request, f"/p/{e['project_id']}"), said, undo=None if form.get("undoing") else undo)
        return go(f"/e/{eid}", "Saved.")

    # -- imports and review -----------------------------------------------------

    def import_form(request, form, error: str = "", pasted: str = "", status: int = 200):
        prompts = {f.stem: f.read_text(encoding="utf-8") for f in sorted(PROMPTS.glob("*.txt"))}
        chosen = (form or request.query_params).get("project", "")
        if not nb.projects() and not error:
            return RedirectResponse("/import/all", status_code=303)
        ai = main_ai(request)
        plain = ""
        if error:
            error = error[:1].upper() + error[1:]
            plain = "That is not in the shape the prompt asks for. Ask the AI to send it again." if "schema" in error else \
                "Paste the AI's whole reply, from the first { to the last }." if "JSON" in error else \
                "Pick a project." if error.startswith("No project") else ""
        return render(request, "import.html", status, AIS=MAIN_AI, ai=ai, prompts={a: prompts[a] for a in MAIN_AI}, error=error, plain=plain,
                      pasted=pasted, chosen=chosen)

    def import_submit(request, form):
        pasted = form.get("json") if isinstance(form.get("json"), str) else ""
        upload = form.get("file")
        if upload is not None and not isinstance(upload, str) and upload.filename:
            pasted = upload.file.read(1_100_000).decode("utf-8", errors="replace")
        try:
            r = imp.run(pasted, project=text(form, "project") or None)
        except AlreadyImported:
            raise
        except NotebookError as exc:
            if '"projects"' in pasted:
                try:
                    return go(f"/import/all/{staging.put(bulk.read_reply(pasted, text(form, 'ai') or 'other'))}")
                except NotebookError:
                    pass
            return import_form(request, form, str(exc), pasted[:20000], 400)
        note = f"This reply is about {r['name_mismatch']}. It was checked against {nb.project(r['project'])['name']}." if r["name_mismatch"] else ""
        return go(f"/imports/{r['import_id']}", note, "error")

    # -- every project at once --------------------------------------------------

    def main_ai(request) -> str:
        asked = request.query_params.get("ai", "")
        if asked in MAIN_AI:
            return asked
        with nb.read() as conn:
            row = conn.execute("SELECT value FROM meta WHERE key='main_ai'").fetchone()
        return row["value"] if row and row["value"] in MAIN_AI else "chatgpt"

    def import_all_form(request, form, error: str = "", pasted: str = "", ai: str = "", status: int = 200):
        ai = ai or main_ai(request)
        prompts = {a: (PROMPTS / "all" / f"{a}.txt").read_text(encoding="utf-8") for a in MAIN_AI}
        return render(request, "import_all.html", status, ai=ai, AIS=MAIN_AI, prompts=prompts, error=error, pasted=pasted,
                      more=request.query_params.get("more", "")[:2000])

    def import_all_submit(request, form):
        ai = text(form, "ai") if text(form, "ai") in MAIN_AI else "other"
        pasted = form.get("json") if isinstance(form.get("json"), str) else ""
        files = [(f.filename, f.file) for f in form.getlist("file") if not isinstance(f, str) and f.filename]
        try:
            found = bulk.read(files, pasted, ai)
            if not found.projects:
                raise NotebookError("no projects could be read. " + " ".join(found.problems[:3]))
        except NotebookError as exc:
            message = str(exc)
            return import_all_form(request, form, message[:1].upper() + message[1:], pasted[:200000], ai, 400)
        with nb.tx() as conn:
            conn.execute("INSERT OR REPLACE INTO meta(key, value) VALUES ('main_ai', ?)", (ai,))
        return go(f"/import/all/{staging.put(found)}")

    def import_all_pick(request, form):
        found = staging.get(request.path_params["id"])
        existing = nb.projects()
        rows = []
        for p in found.projects:
            pid, exact = bulk.suggest(p["name"], existing)
            kinds: dict[str, int] = {}
            for f in p["facts"]:
                kinds[f["kind"]] = kinds.get(f["kind"], 0) + 1
            lead = next((f["text"] for k in ("summary", "status", "goal") for f in p["facts"] if f["kind"] == k), p["facts"][0]["text"])
            rows.append({**p, "target": pid, "exact": exact, "kinds": sorted(kinds.items(), key=lambda k: -k[1]), "lead": lead})
        return render(request, "import_pick.html", found=found, rows=rows, sid=request.path_params["id"])

    def import_all_apply(request, form):
        sid = request.path_params["id"]
        found, picks = staging.get(sid), []
        for i, p in enumerate(found.projects):
            if form.get(f"pick_{i}") == "1":
                target = text(form, f"target_{i}")
                name = text(form, f"name_{i}") or p["name"]
                if not target and not re.search(r"[A-Za-z0-9]", name):
                    raise NotebookError(f"'{name}' needs at least one letter or digit.")
                picks.append((i, target, name))
        if not picks:
            raise NotebookError("Pick at least one project.")
        staging.get(sid, take=True)
        r = bulk.apply(nb, imp, found, picks)
        n, made = len(r["imports"]), len(r["created"])
        message = f"{n_of(n, 'project')}" + (f", {made} new" if made else "") + ". Now pick what to add."
        if r["already"]:
            some = r["already"][0] if len(r["already"]) == 1 else f"{len(r['already'])} projects"
            message = f"{message} {some} came in before." if n else f"Nothing new. {some} came in before."
        if r["failed"]:
            message += f" Failed: {' '.join(r['failed'])}"
        return go("/review", message, "error" if r["failed"] else "ok")

    def group(import_id: str) -> dict:
        info, facts = imp.get(import_id), imp.facts(import_id)
        return {"info": info, "name": nb.project(info["project_id"])["name"], "needs": [f for f in facts if f["open"] and not f["fine"]],
                "fine": [f for f in facts if f["fine"]], "done": [f for f in facts if f["action"]],
                "known": [f for f in facts if f["exact"] and not f["action"] and f["matched"]],
                "twice": [f for f in facts if f["exact"] and not f["action"] and not f["matched"]],
                "gone": {f["id"] for f in facts if f["action"] and f["action"]["action"] in ("accept", "keep_both") and f["action"]["entry_id"]
                         and nb.entry(f["action"]["entry_id"])["state"] == "retracted"}}

    def import_page(request, form):
        g = group(request.path_params["id"])
        g["needs"] += imp.contests(g["info"]["id"])  # cards of another import that decide a claim of this one
        return render(request, "review.html", groups=[g], pending=[], one=g, project=g["info"]["project_id"], project_name=g["name"])

    def review_page(request, form):
        project = request.query_params.get("project")
        if project:
            project = nb.resolve_project(project)
        groups: list[dict] = []
        for g in map(group, imp.open_imports(project)):  # one group per project, however many imports are waiting
            same = next((x for x in groups if x["info"]["project_id"] == g["info"]["project_id"]), None)
            if same:
                same["needs"] += g["needs"]
                same["fine"] += g["fine"]
            else:
                groups.append(g)
        pending = [v for v in wf.pending() if not project or v["origin_project"] == project]
        return render(request, "review.html", groups=groups, pending=pending, one=None, project=project,
                      project_name=nb.project(project)["name"] if project else "")

    def review_decide(request, form):
        fid, action = request.path_params["id"], text(form, "action")
        shown = text(form, "shown")
        if not shown:  # a decision has to say what it was made on
            raise NotebookError("reload the page and choose again.")
        before = imp.fact(fid)
        ai = SOURCE_LABEL.get(before["ai"], "The AI")
        if action.startswith("pick_"):
            f = imp.pick(fid, action[5:], shown=shown)
            return go(back(request, "/review"), "Skipped both." if action == "pick_neither" else "Added." if (f["action"] or {}).get("action") == "accept"
                      else "Skipped the other one. This one still needs you.")
        f = imp.resolve(fid, action, shown=shown)
        mine = before["matched"] or {}
        kept = day(mine["date"]) if mine.get("date") and before["their_date"] and mine["date"][:10] != before["their_date"][:10] else "yours"
        done = {"accept": "Added.", "use_import": f"Changed to {ai}'s.", "use_date": f"Moved to {day(before['their_date'])}.",
                "keep_notebook": f"Kept {kept}.", "keep_both": "Kept both.", "reject": "Skipped."}
        undo = (f["action"]["entry_id"], "retracted", 1) if action == "accept" and f["kind"] not in ("status", "summary") else None
        return go(back(request, "/review"), done[action], undo=undo, link=anyway(f) if action in ("reject", "keep_notebook") else "")

    def review_accept_clean(request, form):
        """Everything that looks fine, and only what the page listed. From one import, or from several."""
        ids = [v for v in form.getlist("fact") if isinstance(v, str)] if "id" in request.path_params else text(form, "facts").split()
        if "id" in request.path_params:
            ids = [i for i in ids if i.rsplit("-", 1)[0] == request.path_params["id"]]
        if not ids:
            raise NotebookError("nothing was chosen.")
        n, known = imp.accept_many(ids), {i["id"] for i in imp.imports()}
        held = [f for f in (imp.fact(x) for x in ids if x.rsplit("-", 1)[0] in known) if f["open"]] if n < len(ids) else []
        if n == 0 and not held:
            return go(back(request, "/review"), "You already did those.")
        projects = len({x.rsplit("-", 1)[0] for x in ids})
        message = f"Added {n}" + (f" to {projects} projects." if projects > 1 else ".")
        return go(back(request, "/review"), message + (f" {len(held)} changed and now need{'s' if len(held) == 1 else ''} you." if held else ""))

    # -- workflows --------------------------------------------------------------

    def card_from(form) -> dict:
        does, dones = form.getlist("step_do"), form.getlist("step_done")
        evs, froms = form.getlist("step_ev"), form.getlist("step_from")
        steps = []
        for n, (do, done) in enumerate(zip(does, dones)):
            if isinstance(do, str) and do.strip():
                step = {"do": do, "done_when": done}
                if n < len(evs) and evs[n]:
                    step["evidence"] = evs[n].split()
                if n < len(froms) and froms[n] in ("source", "team"):
                    step["done_when_from"] = froms[n]
                steps.append(step)
        card = {n: text(form, n) for n in ("name", "purpose", "when_to_use", "tags")}
        card["when_to_use"] = card["when_to_use"] or card["purpose"]
        return {**card, "steps": steps}

    def workflows_page(request, form):
        query = request.query_params.get("q", "")
        kind = request.query_params.get("type", "")
        cards = [c for c in wf.list(query or None) if not kind or c["source_type"] == kind]
        return render(request, "workflows.html", cards=cards, q=query, kind=kind, pending=wf.pending(),
                      total=len(wf.list()))

    def workflow_new(request, form):
        return render(request, "workflow_edit.html", card=None, mode="new")

    def workflow_create(request, form):
        c = wf.save_approved({**card_from(form), "source_type": "user"})
        return go(f"/w/{c['workflow_id']}", "Saved.")

    def workflow_page(request, form):
        card = wf.get(request.path_params["id"])
        asked = request.query_params.get("v", "")
        shown = wf.version(card["workflow_id"], int(asked)) if asked.isdecimal() else \
            wf.version(card["workflow_id"], card["version"] if card["state"] == "active" else card["latest"])
        children = [c for c in wf.all() if c["workflow_id"] != card["workflow_id"]
                    and (c["parent"] or "").startswith(card["workflow_id"] + "@") and c["state"] == "active"]
        evidence = {}
        for step in shown["steps"]:
            for ref in step.get("evidence", []):
                eid, _, n = ref.partition("@")
                try:  # the version that was cited, not whatever the entry says now
                    evidence[ref] = next(h for h in nb.entry_history(eid) if not n or str(h["version"]) == n)
                except (NotebookError, StopIteration):
                    pass
        return render(request, "workflow.html", card=card, v=shown, children=children, evidence=evidence,
                      from_timeline=shown["source_type"] == "learned" and has_evidence(shown))

    def workflow_diff(request, form):
        card = wf.get(request.path_params["id"])
        q = request.query_params
        new = int(q["b"]) if q.get("b", "").isdecimal() else card["latest"]
        old = int(q["a"]) if q.get("a", "").isdecimal() else max(1, new - 1)
        return render(request, "workflow_diff.html", card=card, old=old, new=new,
                      lines=wf.diff(card["workflow_id"], old, new))

    def workflow_edit(request, form):
        card = wf.get(request.path_params["id"])
        asked = request.query_params.get("v", "")
        base = wf.version(card["workflow_id"], int(asked) if asked.isdecimal() else card["version"])
        return render(request, "workflow_edit.html", card=base, mode="tweak", latest=card["latest"])

    def workflow_tweak(request, form):
        wid = request.path_params["id"]
        c = wf.tweak(wid, card_from(form), from_version=the_version(form, "from_version"),
                     fork=form.get("fork") == "1", latest=the_version(form, "latest"))
        origin_id = c["origin_project"]
        if c["source_type"] == "learned" and origin_id in c["projects"] and form.get("from_draft") == "1":
            return go(f"/p/{origin_id}", switched_on(c, origin_id))
        return go(f"/w/{c['workflow_id']}", "Saved.")

    def switched_on(c: dict, pid: str) -> str:
        others = [x["name"] for x in wf.active_for(pid) if x["workflow_id"] != c["workflow_id"]]
        also = f" {', '.join(others)} {'is' if len(others) == 1 else 'are'} also on." if others else ""
        return f"{c['name']} is on.{also}"

    def workflow_decide(request, form):
        wid, action = request.path_params["id"], text(form, "action")
        version = the_version(form, "version")
        if action == "approve":
            now_on = wf.get(wid)
            if now_on["state"] == "active" and text(form, "projects") != ",".join(sorted(now_on["projects"])):
                raise NotebookError("where this workflow is on changed after the page was loaded. Look at it again.")
            c = wf.approve(wid, version)
            if c["source_type"] == "learned" and c["origin_project"] in c["projects"]:
                return go(f"/p/{c['origin_project']}", switched_on(c, c["origin_project"]))
            return go(f"/w/{c['workflow_id']}", "Kept. In use." if c["projects"] else "Kept. Turn it on for a project here.")
        if action == "discard":
            wf.discard(wid, version)
            return go("/review", "Discarded.")
        if action == "set_current":
            wf.set_current(wid, version)
            return go(f"/w/{wid}", f"Version {version} is in use.")
        raise NotebookError("unknown action.")

    def workflow_seed(request, form):
        return go("/workflows", f"{n_of(seeds.install(nb), 'workflow')} added.")

    def workflow_from_url(request, form):
        final, html = urlfetch.fetch(text(form, "url"))
        v = wf.save_pending(urlfetch.draft_card(final, html), source="user", via="url-import")
        return go(f"/w/{v['workflow_id']}", "")

    def activation(request, form):
        pid = request.path_params["id"]
        if text(form, "on") not in ("0", "1") or the_version(form, "version") != wf.get(text(form, "workflow"))["version"]:
            raise NotebookError("this workflow changed after the page was loaded. Look at it again.")
        on = text(form, "on") == "1"
        r = wf.activate(pid, text(form, "workflow"), on, source="user", via="app")
        if request.headers.get("x-requested-with") == "fetch":
            return JSONResponse(r)
        return go(back(request, f"/p/{pid}"), f"Workflow turned {'on' if on else 'off'}.")

    def propose(request, form):
        pid = nb.resolve_project(request.path_params["id"])
        p = proposals.save_proposal(nb, pid, source="user", via="app")
        return go(f"/w/{p['workflow_id']}?v={p['version']}", "")

    # -- the rest -----------------------------------------------------------------

    def search_page(request, form):
        q = request.query_params.get("q", "").strip()
        hits = nb.search(q[:200], limit=60) if q else []
        cards = wf.list(q[:200]) if q else []
        return render(request, "search.html", q=q, hits=hits, cards=cards,
                      names={p["id"]: p["name"] for p in nb.projects()})

    def connect_page(request, form):
        with nb.read() as conn:
            rows = conn.execute("SELECT via, MAX(created_at) AS at FROM entries WHERE via NOT IN ('app','cli','seed','import') AND created_at > ? "
                                "GROUP BY via ORDER BY at DESC", (seeded_at(),)).fetchall()
        names = {"claude-code": "Claude Code", "codex-mcp-client": "Codex"}
        seen = [{"name": names.get(r["via"], r["via"]), "at": r["at"]} for r in rows]
        custom = nb.dir.resolve() != Path("~/.project-notebook").expanduser().resolve()
        return render(request, "connect.html", root=str(ROOT).replace(str(Path.home()), "$HOME"),
                      data_shown=str(nb.dir).replace(str(Path.home()), "$HOME"), port=request.url.port or 8765, seen=seen, custom_dir=custom)

    def not_found(request, exc):
        return render(request, "error.html", 404, message="There is nothing at this address.")

    routes = [
        Route("/", page(home)),
        Route("/projects", page(project_create), methods=["POST"]),
        Route("/p/{id}", page(project_page)),
        Route("/p/{id}/timeline", page(project_timeline)),
        Route("/p/{id}/brief", page(project_brief)),
        Route("/p/{id}/imports", page(project_imports)),
        Route("/p/{id}/entries", page(entry_add), methods=["POST"]),
        Route("/p/{id}/activation", page(activation), methods=["POST"]),
        Route("/p/{id}/propose", page(propose), methods=["POST"]),
        Route("/e/{id}", page(entry_page)),
        Route("/e/{id}/edit", page(entry_edit), methods=["POST"]),
        Route("/import", page(import_form)),
        Route("/import", page(import_submit), methods=["POST"]),
        Route("/import/all", page(import_all_form)),
        Route("/import/all", page(import_all_submit), methods=["POST"]),
        Route("/import/all/{id}", page(import_all_pick)),
        Route("/import/all/{id}", page(import_all_apply), methods=["POST"]),
        Route("/imports/{id}", page(import_page)),
        Route("/imports/{id}/accept-clean", page(review_accept_clean), methods=["POST"]),
        Route("/review", page(review_page)),
        Route("/review/accept-ready", page(review_accept_clean), methods=["POST"]),
        Route("/review/{id}", page(review_decide), methods=["POST"]),
        Route("/workflows", page(workflows_page)),
        Route("/workflows", page(workflow_create), methods=["POST"]),
        Route("/workflows/new", page(workflow_new)),
        Route("/workflows/seed", page(workflow_seed), methods=["POST"]),
        Route("/workflows/from-url", page(workflow_from_url), methods=["POST"]),
        Route("/w/{id}", page(workflow_page)),
        Route("/w/{id}/diff", page(workflow_diff)),
        Route("/w/{id}/edit", page(workflow_edit)),
        Route("/w/{id}/tweak", page(workflow_tweak), methods=["POST"]),
        Route("/w/{id}/decide", page(workflow_decide), methods=["POST"]),
        Route("/search", page(search_page)),
        Route("/connect", page(connect_page)),
        Mount("/static", StaticFiles(directory=HERE / "static")),
    ]

    lifespan = None
    if with_mcp:
        server = build_server(nb)
        routes += server.streamable_http_app().routes  # just /mcp, so unknown pages still get our 404

        @asynccontextmanager
        async def lifespan(app):  # the sub-app's own lifespan never runs, so enter it here
            async with server.session_manager.run():
                yield

    return Starlette(routes=routes, lifespan=lifespan, middleware=[Middleware(LocalOnly)],
                     exception_handlers={404: not_found})
