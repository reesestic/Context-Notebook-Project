"""Write seeds/workflows/*.json. `support` is a short phrase that must appear on the source page."""
import json
from pathlib import Path

A = "https://www.anthropic.com/engineering/"
H = A + "effective-harnesses-for-long-running-agents"
D = A + "harness-design-long-running-apps"
C = A + "effective-context-engineering-for-ai-agents"


def s(do, done, origin, support):
    return {"do": do, "done_when": done, "done_when_from": origin, "support": support}


CARDS = [
    dict(id="one-feature-per-session", name="One feature per session",
         purpose="Make steady progress across sessions without half-finished work.",
         when_to_use="Any build that takes more than one session or more than one AI.",
         tags=["build", "long-running", "handoff"], citation_title="Effective harnesses for long-running agents (Anthropic, 2025)",
         citation_url=H, check_url=H, steps=[
             s("First session only: write a feature list with every item marked failing, a progress file, and an initial commit.",
               "All three exist", "team", "an initial git commit that shows what files were added"),
             s("Start each session by reading the progress file and git log.", "You can say what was finished last", "team",
               "Read the git logs and progress files"),
             s("Run a basic end-to-end check before changing anything.", "The current state works, or the break is written down", "team",
               "end-to-end test before implementing a new feature"),
             s("Pick the highest-priority feature that is not done, and work on only that one.", "One item is named", "source",
               "choose the highest-priority feature"),
             s("Test it end to end, the way a user would, before marking it passing.", "The feature works in the running app", "source",
               "didn’t work end-to-end"),
             s("Commit with a descriptive message and update the progress file.", "Git log and progress file both show it", "source",
               "descriptive commit messages"),
         ]),
    dict(id="plan-build-evaluate", name="Planner, builder, separate evaluator",
         purpose="Keep the one who builds from grading their own work.",
         when_to_use="A build too big for one pass, where quality matters and can be checked against criteria.",
         tags=["build", "review", "multi-agent"], citation_title="Harness design for long-running application development (Anthropic, 2026)",
         citation_url=D, check_url=D, steps=[
             s("Planner: expand the short request into a full product spec. Stay on what, not how.", "The spec covers the whole request", "team",
               "expanded it into a full product spec"),
             s("Before each sprint, builder and evaluator agree on a sprint contract that says what done looks like.",
               "Both agreed before any code was written", "source", "negotiated a sprint contract"),
             s("Builder: build the sprint and write the handoff to a file.", "The evaluator can start from files alone", "source",
               "Communication was handled via files"),
             s("Evaluator: use the running app like a user would and grade it against the contract.", "Every criterion has a grade and a reason", "team",
               "click through the running application the way a user would"),
             s("If any criterion is below its threshold, the sprint fails. Send the feedback back and fix it.",
               "Every criterion is at or above its threshold", "source", "Each criterion had a hard threshold"),
         ]),
    dict(id="lesson-after-failure", name="Write a lesson after each failure",
         purpose="Turn a failed attempt into a note that changes the next attempt.",
         when_to_use="Work with a clear pass or fail signal, such as tests, where you will try again.",
         tags=["learning", "debugging"], citation_title="Reflexion: Language Agents with Verbal Reinforcement Learning (Shinn et al., 2023)",
         citation_url="https://arxiv.org/abs/2303.11366", check_url="https://arxiv.org/html/2303.11366", steps=[
             s("Make an attempt and run the check.", "There is a pass or fail result", "team", "Generate initial trajectory"),
             s("If it failed, write a specific lesson: what went wrong, why, and what to do instead.", "The lesson names a cause and a change", "team",
               "generates nuanced and specific feedback"),
             s("Save the lesson in memory. Keep only the last few so they stay readable.", "The lesson is saved, with at most 3 kept in view", "source",
               "usually set to 1-3"),
             s("Read the lessons before the next attempt and act on them.", "The new attempt changes something the lesson named", "team",
               "conditions its decisions on short and long-term memory"),
             s("Repeat until the check passes or you hit a set number of tries.", "It passes, or the limit is reached and reported", "source", "max trials"),
         ]),
    dict(id="save-only-verified-skills", name="Save only verified skills",
         purpose="Build a library of things that work, and reuse them.",
         when_to_use="Repeated tasks of a similar kind, where a working script or recipe can be used again.",
         tags=["reuse", "learning"], citation_title="Voyager: An Open-Ended Embodied Agent with Large Language Models (Wang et al., 2023)",
         citation_url="https://arxiv.org/abs/2305.16291", check_url="https://arxiv.org/html/2305.16291", steps=[
             s("Search the skill library for anything close to this task first.", "The closest skills were read, or there are none", "team",
               "identify the top-5 relevant skills"),
             s("Write the solution, reusing those skills, and run it.", "It ran, and the output was kept", "team", "environment feedback, execution errors"),
             s("Check that the task is really complete. If not, refine with the errors and run it again.", "A check separate from the code confirms the task", "source",
               "until a self-verification module confirms the task completion"),
             s("Stop after 4 rounds and move to another task.", "Passed, or stopped at round 4 and logged", "source", "stuck after 4 rounds"),
             s("Save the skill only after it is confirmed.", "Nothing unverified is in the library", "source", "commit the program to the skill"),
         ]),
    dict(id="induce-a-workflow", name="Turn finished tasks into workflows",
         purpose="Pull a reusable routine out of work that succeeded.",
         when_to_use="After finishing a task you will do again in a similar form.",
         tags=["learning", "reuse", "meta"], citation_title="Agent Workflow Memory (Wang et al., 2024)",
         citation_url="https://arxiv.org/abs/2409.07429", check_url="https://arxiv.org/html/2409.07429", steps=[
             s("Do the task and keep the record of what was done, in order.", "The record is complete enough to replay", "team", "action trajectory"),
             s("Judge whether it succeeded: yes or no.", "There is a yes or no", "source", "output a binary label"),
             s("Only if it succeeded, extract the routine and leave out details specific to that one task.", "The steps read without knowing the original task", "team",
               "is predicted as success"),
             s("Save the workflow to memory.", "The next session can load it", "team", "integrates these workflows into agent memory"),
             s("Use it on the next similar task, and update it from that result.", "The workflow was used at least once more", "team", "to guide future task-solving"),
         ]),
    dict(id="context-habits", name="Context habits for long work",
         purpose="Keep the important details when a session runs long or restarts.",
         when_to_use="Long sessions, large projects, or work that moves between tools.",
         tags=["context", "long-running", "handoff"], citation_title="Effective context engineering for AI agents (Anthropic, 2025)",
         citation_url=C, check_url=C, steps=[
             s("Load the smallest set of information that fully covers the task.", "Nothing loaded is unused", "team", "minimal set of information"),
             s("Write notes outside the conversation as you go: progress, decisions, open problems.", "A fresh session could continue from the notes", "team",
               "maintaining a NOTES.md file"),
             s("Before the context fills, compact it. Keep decisions, unresolved bugs and implementation details. Drop old tool output.",
               "All three kinds are in the summary", "source", "architectural decisions, unresolved bugs, and implementation details"),
             s("When compacting, get everything relevant first, then cut.", "Nothing needed later is missing", "source", "Start by maximizing recall"),
             s("After a reset, read the notes before continuing.", "Work continues without asking the user to repeat", "team", "the agent reads its own notes"),
         ]),
]

out = Path(__file__).resolve().parents[1] / "seeds" / "workflows"
out.mkdir(parents=True, exist_ok=True)
for card in CARDS:
    card["source_type"] = "research"
    (out / f"{card['id']}.json").write_text(json.dumps(card, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
print(f"wrote {len(CARDS)} cards")
