---
name: fde-meeting
description: Prepares a meeting with the client or turns a transcript and notes into decisions, actions with owner and due date, and risks. Use for "prepare the meeting", "I just left the meeting" or when someone pastes a transcript.
---

## Before

Read `projeto.md`, `decisoes.md`, `.fdetools/fde summary` and the latest note. Deliver half a page: what needs to be decided, the questions in order of importance, what we owe the client and the delicate subject, if there is one.

## After

1. Use the pasted text, the file you were given or the transcript from a connected MCP.
2. Extract, without saving yet:
   - **Decisions:** only what was actually decided, with who decided and why. "It would be nice" and "let's see" are not decisions.
   - **Actions:** verb, owner and due date. If no owner or date was stated, write "to be confirmed" and do not guess. Turn "Friday" into a date counting from the day of the meeting.
   - **Risks and scope changes:** above all, new requests made in passing.
   - **Access:** requested, granted or denied, for the table of systems in `projeto.md`.
   - **Contradictions** with `decisoes.md` or `projeto.md`.
3. Show the list and ask for corrections. Transcripts get names and numbers wrong; highlight the ones that look suspicious.
4. After the ok, save the note in `.fdetools/registros/reunioes/YYYY-MM-DD-subject.md`, record actions and decisions through the CLI with `--source` pointing to the note, and update `projeto.md`. If the due date is to be confirmed, leave `--due` out.
5. Offer the recap message for the client: decisions, who does what by when, and open points. Draft only.
