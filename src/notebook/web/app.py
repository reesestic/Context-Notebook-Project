"""The local web app. Server-rendered pages, one stylesheet, a little JavaScript."""

from __future__ import annotations

import re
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
from .. import urlfetch
from ..imports import AlreadyImported, Imports, is_strong
from ..mcp_server import build_server
from ..store import KINDS, Notebook, NotebookError, local_date, today
from ..workflows import Workflows
from .security import LocalOnly

HERE = Path(__file__).parent
ROOT = HERE.parents[2]
PROMPTS = ROOT / "prompts"

KIND_LABEL = {
    "summary": "Summary", "goal": "Goal", "status": "Status", "decision": "Decision", "question": "Open question",
    "person": "Person", "link": "Link", "deadline": "Deadline", "event": "Event", "note": "Note", "lesson": "Lesson",
}
SECTION_LABEL = {
    "decision": "Decisions", "question": "Open questions", "goal": "Goals", "deadline": "Deadlines",
    "event": "What happened", "lesson": "Lessons", "note": "Notes", "person": "People", "link": "Links",
}
PLURAL = {"summary": "summaries", "goal": "goals", "status": "statuses", "decision": "decisions", "question": "open questions",
          "person": "people", "link": "links", "deadline": "deadlines", "event": "events", "note": "notes", "lesson": "lessons"}
SOURCE_LABEL = {"user": "You", "claude": "Claude", "codex": "Codex", "chatgpt": "ChatGPT", "gemini": "Gemini",
                "import": "Import", "other": "Other"}

MAIN_AI = {"chatgpt": "ChatGPT", "claude": "Claude", "gemini": "Gemini", "other": "Another AI"}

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


def clock(value: str) -> str:
    dt = datetime.fromisoformat(value.replace("Z", "+00:00")).astimezone()
    return f"{dt.hour % 12 or 12}:{dt.minute:02d} {'AM' if dt.hour < 12 else 'PM'}"


CHANNELS = {"app": "in the app", "cli": "from the command line", "import": "from an import", "seed": "",
            "claude-code": "through Claude Code", "codex-mcp-client": "through Codex", "url-import": "from a web page"}


def channel(entry: dict) -> str:
    return CHANNELS.get(entry["via"], f"through {entry['via']}")


def fresh(entry: dict, after: str = "") -> bool:
    """Written in the last five minutes, and not part of the demo's starting data."""
    then = datetime.fromisoformat(entry["created_at"].replace("Z", "+00:00"))
    return entry["created_at"] > after and (datetime.now(then.tzinfo) - then).total_seconds() < 300


def plain_reason(fact: dict) -> str:
    r = fact["reason"]
    for needle, words in (("date differs", "The dates do not match."), ("time differs", "The times do not match."),
                          ("number differs", "The numbers do not match."), ("link differs", "The links do not match."),
                          ("name differs", "The names do not match."), ("direction", "The direction is reversed."),
                          ("negated", "One says the opposite."), ("described differently", "Same person, described differently."),
                          ("different person", "Same role, different person."), ("different choice", "A different choice on the same subject."),
                          ("wording does not match", "Same subject, different words.")):
        if needle in r:
            return words
    return r[:1].upper() + r[1:] + "."


def flagtext(flag: str, ai: str) -> str:
    """Flags in words for the person deciding."""
    return {"evidence is inferred": f"{ai} guessed this from something else", "evidence is unknown": f"{ai} does not know where this came from",
            "no evidence given": f"{ai} gave no source", "evidence has no detail": "The source has no detail",
            "low confidence": f"{ai} is not sure", "a number the notebook has not seen": "It has a number your notebook has never seen",
            "a link the notebook has not seen": "It has a link your notebook has never seen",
            "a name the notebook has not seen": "It has a name your notebook has never seen",
            "a date the notebook has not seen": "It is a date your notebook has never seen",
            "close to something the notebook says": "It is close to something your notebook says"}.get(flag, flag[:1].upper() + flag[1:])


def source_line(fact: dict, ai: str) -> str:
    """Make it plain that the confidence is the other AI's claim, not ours."""
    sure = {"high": "says it is sure", "medium": "says it is fairly sure", "low": "says it is not sure"}[fact["confidence"]]
    ev = fact["evidence"] or {}
    kind = {"user_said": "you said it", "document": "a document", "conversation": "an earlier chat",
            "inferred": "it worked this out itself"}.get(ev.get("type"))
    if not kind:
        return f"{ai} {sure} and gave no source."
    detail = f' ("{ev["detail"]}")' if ev.get("detail") else ""
    return f"{ai} {sure}. Source it gave: {kind}{detail}."


VIA_AI = {"claude-code": "claude", "codex-mcp-client": "codex"}


def hand(entry: dict) -> str:
    """The AI that did the writing, when the words are said to be the user's."""
    via = entry.get("author_via") or entry["via"]
    return VIA_AI.get(via, "") if (entry.get("author") or entry["source"]) == "user" else ""


def via_note(entry: dict) -> str:
    """Say something only when the channel does not match the claimed source."""
    via, source = entry["via"].lower(), entry["source"]
    if via == "import":
        return "from an import"
    if source == "user" and via not in ("app", "cli", "seed"):
        return "" if hand(entry) else channel(entry)
    return ""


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
env.filters.update(hand=hand, flagtext=flagtext, clock=clock, channel=channel, fresh=fresh, plain_reason=plain_reason, source_line=source_line,
                   linkify=linkify, day=day, until=until, ago=ago, via_note=via_note, strong=is_strong)
env.globals.update(KIND_LABEL=KIND_LABEL, PLURAL=PLURAL, SECTION_LABEL=SECTION_LABEL, SOURCE_LABEL=SOURCE_LABEL, KINDS=KINDS,
                   today=today, origin=origin)


def create_app(nb: Notebook | None = None, *, with_mcp: bool = True) -> Starlette:
    nb = nb or Notebook()
    wf, imp, staging = Workflows(nb), Imports(nb), bulk.Staging()

    # -- helpers --------------------------------------------------------------

    def render(request: Request, template: str, status: int = 200, **data) -> HTMLResponse:
        waiting = len(imp.queue()) + len(wf.pending())
        flash = request.cookies.get("flash")
        kind, _, text = unquote(flash).partition("|") if flash else ("", "", "")
        html = env.get_template(template).render(
            request=request, path=request.url.path, waiting=waiting, flash_kind=kind, flash=text,
            all_projects=nb.projects(), data_dir=str(nb.dir), is_demo=bool(seeded_at()), fresh_after=seeded_at(),
            **data)
        response = HTMLResponse(html, status_code=status)
        if flash:
            response.delete_cookie("flash")
        return response

    def seeded_at() -> str:
        with nb.read() as conn:
            row = conn.execute("SELECT value FROM meta WHERE key='demo_seeded_at'").fetchone()
        return row["value"] if row else ""

    def go(url: str, message: str = "", kind: str = "ok") -> RedirectResponse:
        response = RedirectResponse(url, status_code=303)
        if message:
            message = message[:1].upper() + message[1:]
            response.set_cookie("flash", quote(f"{kind}|{message[:600]}"), httponly=True, samesite="strict", max_age=30)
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
                return go(f"/imports/{exc.import_id}", "You already imported this. Here it is.")
            except bulk.Used:
                return go("/review", "You already imported these. Anything waiting is here.")
            except (NotebookError, ValueError) as exc:
                message = str(exc) if isinstance(exc, NotebookError) else "That did not work. Check what you typed."
                if request.method == "POST":
                    return go(back(request), message, "error")
                return render(request, "error.html", 404, message=message)
        return endpoint

    def text(form, name: str) -> str:
        value = form.get(name)
        return value.strip() if isinstance(value, str) else ""

    # -- projects -------------------------------------------------------------

    def home(request, form):
        projects = nb.projects()
        for p in projects:
            p["active"] = wf.active_for(p["id"])
            p["waiting"] = len(imp.queue(p["id"]))
            wrote = [e["source"] for e in nb.entries(p["id"], include_done=True)]
            p["writers"] = sorted(set(wrote), key=wrote.count, reverse=True)
        return render(request, "projects.html", projects=projects)

    def project_create(request, form):
        p = nb.create_project(text(form, "name"), text(form, "summary"))
        return go(f"/p/{p['id']}", "Project created.")

    def project_page(request, form):
        p = nb.project(request.path_params["id"])
        entries = nb.entries(p["id"], include_done=True)
        by_kind: dict[str, list] = {}
        for e in entries:
            by_kind.setdefault(e["kind"], []).append(e)
        for kind in ("decision", "lesson", "note", "event"):
            by_kind.get(kind, []).reverse()
        by_kind.get("event", []).sort(key=lambda e: e["date"] or local_date(e["first_at"]), reverse=True)
        by_kind.get("deadline", []).sort(key=lambda e: e["date"] or "9999")
        for kind in by_kind:
            by_kind[kind].sort(key=lambda e: e["state"] == "done")
        active = wf.active_for(p["id"])
        on = {c["workflow_id"] for c in active}
        sources: dict[str, int] = {}
        for e in entries:
            sources[e["source"]] = sources.get(e["source"], 0) + 1
        after = seeded_at()
        arrived = [e for e in entries if e["via"] == "import" and fresh(e, after)]
        return render(request, "project.html", p=p, arrived=arrived, learned_on=any(c["source_type"] == "learned" for c in active),
                      by_kind=by_kind, active=active, tab="overview",
                      inactive=[c for c in wf.list() if c["workflow_id"] not in on],
                      waiting_here=len(imp.queue(p["id"])), sources=sorted(sources.items(), key=lambda s: -s[1]),
                      proposals=[v for v in wf.pending() if v["origin_project"] == p["id"]])

    def project_timeline(request, form):
        p = nb.project(request.path_params["id"])
        rows = nb.timeline(p["id"], limit=401)
        truncated, rows = len(rows) > 400, rows[:400]
        latest: dict[str, int] = {}
        for r in rows:
            latest[r["entry_id"]] = max(latest.get(r["entry_id"], 0), r["version"])
        days: list[tuple[str, list]] = []
        for r in rows:
            r["is_latest"] = latest[r["entry_id"]] == r["version"]
            d = local_date(r["created_at"])
            if not days or days[-1][0] != d:
                days.append((d, []))
            days[-1][1].append(r)
        return render(request, "timeline.html", p=p, days=days, tab="timeline", truncated=truncated, shown=len(rows))

    def project_brief(request, form):
        p = nb.project(request.path_params["id"])
        return render(request, "brief.html", p=p, brief=session_context.build(nb, p["id"]), tab="brief")

    def project_imports(request, form):
        p = nb.project(request.path_params["id"])
        return render(request, "project_imports.html", p=p, imports=imp.imports(p["id"]), tab="imports")

    def entry_add(request, form):
        pid = nb.resolve_project(request.path_params["id"])
        kind, body, why, when = (text(form, n) for n in ("kind", "text", "why", "date"))
        if kind == "decision":
            nb.record_decision(pid, body, why, date=when or None)
        elif kind == "deadline" and not when:
            raise NotebookError("A deadline needs a date.")
        else:
            nb.add_entry(pid, kind, body, why=why or None, date=when or None)
        return go(f"/p/{pid}", f"{KIND_LABEL.get(kind, 'Entry')} added.")

    def entry_page(request, form):
        history = nb.entry_history(request.path_params["id"])
        e = history[-1]
        origin = imp.get(e["import_id"]) if e["import_id"] else None
        return render(request, "entry.html", e=e, history=list(reversed(history)), p=nb.project(e["project_id"]),
                      origin=origin)

    def entry_edit(request, form):
        eid = request.path_params["id"]
        changes = {n: text(form, n) or None for n in ("text", "why", "date", "state") if n in form}
        e = nb.edit_entry(eid, **changes)
        if form.get("next") == "project":
            return go(f"/p/{e['project_id']}", "Saved. The earlier version is in its history.")
        return go(f"/e/{eid}", f"Saved as version {e['version']}.")

    # -- imports and review -----------------------------------------------------

    def import_form(request, form, error: str = "", pasted: str = "", status: int = 200):
        prompts = {f.stem: f.read_text(encoding="utf-8") for f in sorted(PROMPTS.glob("*.txt"))}
        chosen = (form or request.query_params).get("project", "")
        return render(request, "import.html", status, prompts=prompts, error=error, pasted=pasted, chosen=chosen)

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
            return import_form(request, form, str(exc), pasted[:20000], 400)
        message = f"{r['facts']} claims checked. {r['waiting']} need your decision, {r['duplicate']} already known."
        if r["name_mismatch"]:
            message += f" Note: the export says it is about '{r['name_mismatch']}'."
        return go(f"/imports/{r['import_id']}", message)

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
        prompt = (PROMPTS / "all" / f"{ai}.txt").read_text(encoding="utf-8")
        return render(request, "import_all.html", status, ai=ai, AIS=MAIN_AI, prompt=prompt, error=error, pasted=pasted,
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
        counts = [imp.counts(i) for i in r["imports"]]
        waiting, known = sum(c["waiting"] for c in counts), sum(c["duplicate"] for c in counts)
        message = f"{n} project{'s' if n != 1 else ''} imported, {made} new. {waiting} claims wait for you below"
        message += f", {known} may already be known." if known else "."
        if r["already"]:
            message += f" Already imported before: {', '.join(r['already'])}."
        if r["failed"]:
            message += f" Failed: {' '.join(r['failed'])}"
        if not n:
            return go("/review", message if r["failed"] else f"Nothing new. Already imported before: {', '.join(r['already'])}.",
                      "error" if r["failed"] else "ok")
        return go("/review", message, "error" if r["failed"] else "ok")

    def review_accept_ready(request, form):
        """The ready claims of several imports, and only the ones the page listed."""
        wanted: dict[str, list[str]] = {}
        for fid in text(form, "facts").split():
            wanted.setdefault(fid.rsplit("-", 1)[0], []).append(fid)
        n = sum(imp.accept_clean(i, ids) for i, ids in wanted.items())
        if n == 0:
            return go("/review", "Those were already decided.")
        held = sum(len(ids) for ids in wanted.values()) - n
        message = f"{n} claim{'s' if n != 1 else ''} added to {len(wanted)} project{'s' if len(wanted) != 1 else ''}."
        if held:
            message += f" {held} did not go in, because {'it' if held == 1 else 'each'} turned out to repeat or contradict another one. Look below."
        return go("/review", message)

    def import_page(request, form):
        info = imp.get(request.path_params["id"])
        facts = imp.facts(info["id"])
        tally = {"conflict": 0, "check": 0, "clean": 0, "known": 0, "decided": 0}
        for f in facts:  # parts that add up to the whole
            key = "decided" if f["action"] else {"duplicate": "known", "conflict": "conflict"}.get(
                f["classification"], "clean" if f["clean"] else "check")
            tally[key] += 1
        return render(request, "import_detail.html", info=info, facts=facts, tally=tally, p=nb.project(info["project_id"]))

    def review_page(request, form):
        project = request.query_params.get("project")
        # whole imports, so near misses filed as already known are on screen here too
        groups = [{"info": imp.get(i), "facts": imp.facts(i)} for i in imp.open_imports(project)]
        pending = [v for v in wf.pending() if not project or v["origin_project"] == project]
        if project is None and len(groups) > 2:  # after a mass import, one line per project instead of one very long page
            for g in groups:
                todo = [f for f in g["facts"] if not f["action"]]
                g["ready"] = [f for f in todo if f["clean"]]
                g["conflict"] = sum(f["classification"] == "conflict" for f in todo)
                g["check"] = sum(f["classification"] == "new" and not f["clean"] for f in todo)
                g["known"] = sum(f["classification"] == "duplicate" and not f["exact"] for f in todo)
            return render(request, "review_many.html", groups=groups, pending=pending,
                          ready=[f for g in groups for f in g["ready"]], names={p["id"]: p["name"] for p in nb.projects()})
        return render(request, "review.html", groups=groups, pending=pending, project=project,
                      names={p["id"]: p["name"] for p in nb.projects()})

    def review_decide(request, form):
        before = imp.fact(request.path_params["id"])
        f = imp.resolve(request.path_params["id"], text(form, "action"), text=text(form, "text") or None,
                        shown=text(form, "shown") if "shown" in form else None)
        ai = SOURCE_LABEL.get(f["ai"], "The AI")
        claim = f["text"] if len(f["text"]) <= 90 else f["text"][:87] + "..."
        mine = before["matched"] or {}
        kept = day(mine["date"]) if mine.get("date") and f["date"] and mine["date"][:10] != f["date"][:10] else "your notebook's version"
        done = {"accept": f'Added: "{claim}"', "use_import": f'Changed to: "{claim}" The old version is in its history.',
                "use_date": f"Moved to {day(f['date'])}. The old date is in its history.",
                "keep_notebook": f'Kept {kept}. {ai}\'s claim was not added.', "keep_both": f'Kept both. Added: "{claim}"',
                "reject": f'Not added: "{claim}"'}
        return go(back(request, "/review"), done[f["action"]["action"]])

    def review_accept_clean(request, form):
        ids = [v for v in form.getlist("fact") if isinstance(v, str)] if "fact" in form else None
        n = imp.accept_clean(request.path_params["id"], ids)
        if n == 0:
            return go(back(request, "/review"), "Those were already decided.")
        return go(back(request, "/review"), f"{n} claim{'s' if n != 1 else ''} added to the notebook.")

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
        return go(f"/w/{c['workflow_id']}", "Workflow saved.")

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
        return render(request, "workflow_edit.html", card=base, mode="tweak")

    def workflow_tweak(request, form):
        wid = request.path_params["id"]
        c = wf.tweak(wid, card_from(form), from_version=int(text(form, "from_version") or 1),
                     fork=form.get("fork") == "1")
        origin_id = c["origin_project"]
        if c["source_type"] == "learned" and origin_id in c["projects"] and form.get("from_draft") == "1":
            return go(f"/p/{origin_id}", switched_on(c, origin_id))
        return go(f"/w/{c['workflow_id']}", f"Saved as version {c['version']}. Earlier versions are still there.")

    def switched_on(c: dict, pid: str) -> str:
        others = [x["name"] for x in wf.active_for(pid) if x["workflow_id"] != c["workflow_id"]]
        also = f" {', '.join(others)} {'is' if len(others) == 1 else 'are'} also on." if others else ""
        return f"{c['name']} is on. {len(c['steps'])} steps. Every AI that loads this project gets them.{also}"

    def workflow_decide(request, form):
        wid, action = request.path_params["id"], text(form, "action")
        version = int(text(form, "version") or 1)
        if action == "approve":
            c = wf.approve(wid, version)
            if c["source_type"] == "learned" and c["origin_project"] in c["projects"]:
                return go(f"/p/{c['origin_project']}", switched_on(c, c["origin_project"]))
            return go(f"/w/{c['workflow_id']}", "Approved. Switch it on for a project with the switches on this page.")
        if action == "discard":
            wf.discard(wid, version)
            return go("/review", "Discarded.")
        if action == "set_current":
            wf.set_current(wid, version)
            return go(f"/w/{wid}", f"Switched to version {version}.")
        raise NotebookError("unknown action.")

    def workflow_from_url(request, form):
        final, html = urlfetch.fetch(text(form, "url"))
        v = wf.save_pending(urlfetch.draft_card(final, html), source="user", via="url-import")
        return go(f"/w/{v['workflow_id']}", "Draft saved. Check the steps against the page before you approve it.")

    def activation(request, form):
        pid = request.path_params["id"]
        on = text(form, "on") == "1"
        r = wf.activate(pid, text(form, "workflow"), on, source="user", via="app")
        if request.headers.get("x-requested-with") == "fetch":
            return JSONResponse(r)
        return go(back(request, f"/p/{pid}"), f"Workflow switched {'on' if on else 'off'}.")

    def propose(request, form):
        pid = nb.resolve_project(request.path_params["id"])
        p = proposals.save_proposal(nb, pid, source="user", via="app")
        return go(f"/w/{p['workflow_id']}?v={p['version']}", f"Drafted from {p['used']} timeline entries.")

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
        Route("/review/accept-ready", page(review_accept_ready), methods=["POST"]),
        Route("/review/{id}", page(review_decide), methods=["POST"]),
        Route("/workflows", page(workflows_page)),
        Route("/workflows", page(workflow_create), methods=["POST"]),
        Route("/workflows/new", page(workflow_new)),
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
