> AI-written internal notes for the team. Not the submission README.

# Fresh clone check, 2026-11-30 23:40 EST

```
$ git log --oneline -1
1f4bc4c Fix all 12 findings of code review 2, with tests including a real browser
$ uv sync
 + urllib3==2.8.0
 + uvicorn==0.55.0
$ uv run pytest
300 passed in 32.46s
$ scripts/demo_reset.sh
demo data reset in /private/tmp/nb-final-38577/demo/data: 2 projects, 33 entries, 6 workflows
$ uv run python scripts/rehearse.py
rehearsal passed in 1.9s; workflows on: ['One feature per session', 'How we ship a class project']; screenshots in demo/fallback
$ ls | grep -i readme   (must be empty)
```
