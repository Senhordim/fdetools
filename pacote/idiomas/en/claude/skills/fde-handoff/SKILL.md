---
name: fde-handoff
description: Prepares the handover of the project to the client's team, to support or to another FDE, with a runbook and open points. Use for project closing, vacation, a change of owner or "document it for handoff".
---

The test: someone who has never seen the project can operate it on a Monday morning without calling you.

1. Ask who will receive it, if that is not clear. It sets the technical level.
2. Read all the project's records and, with `fde-investigador`, check in the code the commands, variables and jobs that the document will mention.
3. Write `.fdetools/registros/documentos/handoff.md`:
   - What it is, who it serves and what result it delivers today
   - Map: systems, repositories, environments, integrations
   - Operation: start, deploy, roll back, check health. Exact commands
   - When it breaks: symptom, check, action, who to escalate to
   - Access: what is needed and who grants it, without values. Start from the table of systems in `projeto.md`
   - Decisions that look odd and why they were made
   - Open points, debts and known risks
   - People and who to contact about each subject
4. Mark each procedure as "tested on YYYY-MM-DD" or "not tested". Never claim that you tested something you did not run.
5. Bring in `fde-revisor` and fix what it finds.
6. Record the handover actions: transfer access, a shadowing session and revocation of the FDE's access.
