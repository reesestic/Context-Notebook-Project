> AI-written internal notes for the team. Not the submission README.

# Fresh clone check, 2026-11-30 22:36 EST
```
$ git log --oneline -1
5a8ac32 Demo rehearsed with both CLIs from an empty folder, fallbacks saved
$ uv sync
 + typing-inspection==0.4.5
 + urllib3==2.8.0
 + uvicorn==0.55.0
$ uv run pytest
........................................................................ [ 65%]
........................................................................ [ 98%]
....                                                                     [100%]
220 passed in 12.20s
$ scripts/demo_reset.sh
demo data reset in /private/tmp/nb-fresh-34454/demo/data: 2 projects, 33 entries, 6 workflows
$ uv run python scripts/rehearse.py
rehearsal passed in 4.1s; workflows on: ['One feature per session', 'How we ship a class project']; screenshots in demo/fallback
$ git status --short
 M demo/fallback/1-project.png
 M demo/fallback/1-projects.png
 M demo/fallback/2-import-done.png
 M demo/fallback/2-import.png
 M demo/fallback/5-ai-sees.png
 M demo/fallback/5-proposal.png
 M demo/fallback/5-tweaked.png
$ ls README* 2>/dev/null
(eval):1: no matches found: README*
```
