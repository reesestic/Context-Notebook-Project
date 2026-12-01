> AI-written internal notes for the team. Not the submission README.

# Fresh clone check, 2026-12-01 00:11 EST

```
$ git log --oneline -1
26b33a5 Live check of all 14 tools, eval version note, decisions, progress
$ uv sync
 + urllib3==2.8.0
 + uvicorn==0.55.0
$ uv run pytest
346 passed in 34.53s
$ scripts/demo_reset.sh
demo data reset in /private/tmp/nb-last-47810/demo/data: 2 projects, 33 entries, 6 workflows
$ uv run python scripts/rehearse.py
rehearsal passed in 2.0s; workflows on: ['One feature per session', 'How we ship a class project']; screenshots in demo/fallback
$ uv run notebook demo --port 8799   (then GET /)
200
$ ls | grep -i readme   (must be empty)
```
