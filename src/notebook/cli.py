"""Command line: serve the app, run the MCP server, back up, rebuild, reset the demo."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from .store import Notebook, NotebookError


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="notebook", description="User-owned project notebook.")
    sub = parser.add_subparsers(dest="cmd", required=True)
    serve = sub.add_parser("serve", help="open the web app (and MCP over HTTP at /mcp)")
    serve.add_argument("--port", type=int, default=8765)
    serve.add_argument("--data", help="notebook folder (default: PROJECT_NOTEBOOK_DIR or ~/.project-notebook)")
    demo = sub.add_parser("demo", help="reset the demo data and serve it")
    demo.add_argument("--port", type=int, default=8765)
    sub.add_parser("demo-reset", help="reset the demo data only")
    sub.add_parser("mcp", help="run the MCP server on stdio")
    sub.add_parser("seed", help="install the seeded workflow library")
    ctx = sub.add_parser("context", help="print the brief an AI gets for a project")
    ctx.add_argument("project")
    imp = sub.add_parser("import", help="check an export file; facts wait for review in the app")
    imp.add_argument("file")
    imp.add_argument("--project")
    lnk = sub.add_parser("link", help="add a one-line pointer to a code folder's AGENTS.md and CLAUDE.md")
    lnk.add_argument("project")
    lnk.add_argument("folder")
    bak = sub.add_parser("backup", help="write a single-file copy of the database")
    bak.add_argument("target")
    reb = sub.add_parser("rebuild", help="build a new notebook from the plain files of another")
    reb.add_argument("source")
    reb.add_argument("target")
    args = parser.parse_args(argv)

    try:
        if args.cmd == "mcp":
            from .mcp_server import main as mcp_main

            mcp_main()
        elif args.cmd in ("serve", "demo"):
            import uvicorn

            from .web.app import create_app

            if args.cmd == "demo":
                from .demo import DATA, reset

                reset()
                nb = Notebook(DATA)
            else:
                nb = Notebook(args.data) if args.data else Notebook()
            print(f"Notebook: {nb.dir}\nOpen http://127.0.0.1:{args.port}")
            uvicorn.run(create_app(nb), host="127.0.0.1", port=args.port, log_level="warning")
        elif args.cmd == "demo-reset":
            from .demo import reset

            print(reset())
        elif args.cmd == "seed":
            from .seeds import install

            print(f"{install(Notebook())} workflows added")
        elif args.cmd == "context":
            from .context import build

            print(build(Notebook(), args.project)["text"])
        elif args.cmd == "import":
            from .imports import Imports

            raw = Path(args.file).read_text(encoding="utf-8")
            print(json.dumps(Imports(Notebook()).run(raw, project=args.project, via="cli"), indent=2))
        elif args.cmd == "link":
            from .link import link

            for path in link(Notebook(), args.project, args.folder):
                print(path)
        elif args.cmd == "backup":
            print(Notebook().backup(args.target))
        elif args.cmd == "rebuild":
            from .mirror import rebuild

            print(rebuild(args.source, args.target).dir)
    except (NotebookError, OSError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
