"""Call all 14 tools on the real server process over stdio, with a throwaway notebook. Needs the network for one call."""
import asyncio
import json
import sys
import tempfile

from mcp import Client, StdioServerParameters
from mcp.types import Implementation

CALLS = [
    ("create_project", dict(name="Tool Check", summary="A throwaway project.")),
    ("list_projects", {}),
    ("add_entry", dict(project="tool-check", kind="deadline", text="Hand in", date="2099-01-02")),
    ("update_entry", dict(entry_id="$entry", date="2099-01-03")),
    ("record_decision", dict(project="tool-check", decision="Use SQLite", why="One file")),
    ("add_entry", dict(project="tool-check", kind="event", text="Read the brief and picked a scope")),
    ("add_entry", dict(project="tool-check", kind="event", text="Built the first version")),
    ("add_entry", dict(project="tool-check", kind="event", text="Tested it")),
    ("search", dict(query="SQLite")),
    ("search", dict(project="tool-check", kind="event")),
    ("import_export", dict(json={"schema_version": "1.0", "ai": "chatgpt", "project": "Tool Check",
                                 "facts": [{"kind": "deadline", "text": "Hand in", "date": "2099-01-09", "confidence": "high"}]})),
    ("propose_workflow_from_history", dict(project="tool-check")),
    ("save_workflow", dict(card=dict(name="My flow", purpose="p", when_to_use="w", steps=["One", "Two"]))),
    ("activate_workflow", dict(project="tool-check", id="my-flow")),  # must be refused: still a draft
    ("get_workflow", dict(id="my-flow")),  # must be refused too
    ("list_workflows", {}),
    ("import_workflow_from_url", dict(url="https://www.anthropic.com/engineering/effective-harnesses-for-long-running-agents")),
    ("get_session_context", dict(project="tool-check")),
]
REFUSED = {("activate_workflow", "my-flow"), ("get_workflow", "my-flow")}


async def main():
    env = {"PROJECT_NOTEBOOK_DIR": tempfile.mkdtemp()}
    server = StdioServerParameters(command=sys.executable, args=["-m", "notebook.mcp_server"], env=env)
    entry, seen, bad = None, set(), 0
    async with Client(server, client_info=Implementation(name="codex-mcp-client", version="1"), mode="legacy") as c:
        names = {t.name for t in (await c.list_tools()).tools}
        for tool, args in CALLS:
            args = {k: entry if v == "$entry" else v for k, v in args.items()}
            r = await c.call_tool(tool, args)
            text = " ".join("".join(getattr(b, "text", "") for b in r.content).split())
            if tool == "add_entry" and entry is None:
                entry = json.loads(text)["entry_id"]
            expected = (tool, args.get("id")) in REFUSED
            ok = bool(r.is_error) == expected
            bad += not ok
            seen.add(tool)
            print(f"{'ok ' if ok else 'BAD'} {tool}({json.dumps(args)[:110]})\n      -> {'refused: ' if r.is_error else ''}{text[:230]}")
    print(f"\n{len(seen)} of {len(names)} tools called, {bad} unexpected results, never called: {sorted(names - seen) or 'none'}")
    sys.exit(1 if bad or names - seen else 0)


asyncio.run(main())
