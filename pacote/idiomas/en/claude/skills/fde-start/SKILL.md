---
name: fde-start
description: Prepares the project's context right after fdetools is installed, in an existing repository or an empty folder. Use for "start the project", "set up fdetools", "get to know this code" or when projeto.md is still all "to be confirmed".
---

Fill in `.fdetools/registros/projeto.md` with what is known and show what is missing.

**If there is code already:**
1. Use `fde-investigador` to answer: what the system does and for whom, how it is run and deployed, which integrations it has and where the visible risks are. Ask for evidence.
2. Show in a few lines what it found and ask the person to tell you what the code does not show: the problem, the client, the people, the deadlines. Accept a pasted email, proposal or notes.

**If the folder is empty:**
1. Ask the person to describe the idea or the client's request in their own way. Do not run a questionnaire.
2. Do not create code now.

**In both cases:**
1. Propose the content of `projeto.md`. Separate what was said, what came from the code (with the file) and what is inference. Everything else stays "to be confirmed".
2. Fill in the table of systems under Environment: the integrations seen in the code go in with access "to be confirmed", and the person says what they have already requested, from whom and when. Never write down the credential, only where it is kept. If an old `projeto.md` does not have the table, offer to add it with the columns from `.fdetools/modelos/registros/projeto.md`.
3. Save after the ok.
4. End with the three gaps that could hurt the project the most and who to ask about each one. If the problem is still vague, suggest the `discovery` squad with `/fde-squad` or, for something quick, `/fde-scope`.
