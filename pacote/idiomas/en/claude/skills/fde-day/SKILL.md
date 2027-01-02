---
name: fde-day
description: Builds the FDE's plan for the day from the project's actions, due dates and risks, and closes the day by recording what changed. Use for "what do I have today", "good morning", "where do I start" or "close the day".
---

## Start the day

1. Run `.fdetools/fde summary`. Read `projeto.md` and the latest meeting.
2. If a calendar, tickets or messages are connected through MCP, check only what belongs to this project. If not, go on without them and say that you did not check.
3. Answer in one screen:
   - **Do first:** a single thing, with the reason. Prefer what unblocks other people or is due soonest.
   - **Then:** up to three items.
   - **Follow up:** what depends on other people, including pending access, with a message ready to copy.
   - **Watch:** a risk, a delay or a milestone coming up. Leave it out if there is none.

If everything is overdue, do not list everything as urgent: propose what to renegotiate.

## Close the day

1. Ask what moved forward, in a single question. If the work was done in this conversation, propose the list yourself.
2. Update actions and decisions through the CLI, and risks and milestones in `projeto.md`.
3. Show what changed and what tomorrow's first step is.
