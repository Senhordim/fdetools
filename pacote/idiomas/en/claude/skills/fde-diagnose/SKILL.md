---
name: fde-diagnose
description: Leads the investigation of a problem in the client's environment, from symptom to proven cause, and prepares the communication. Use for an incident, an error, "it stopped working", slowness, wrong data or an escalation.
---

**If there is impact right now:** first reduce the damage (revert, turn the feature off, work around it) and only then look for the cause. Propose the mitigation and wait for the ok. Offer a short message to the client right away: what we know, what we are doing and when the next update will come.

1. **Define the limits:** what happens, what should happen, since when, who is affected and who is not, what changed before it.
2. **Gather evidence** without changing anything: logs, metrics, commits, configuration, data. Use `fde-investigador` for code. Ask the person for what you cannot reach, with a ready, read-only command.
3. **List hypotheses** and what each one predicts. First test the one that is cheap and rules out the most possibilities. One change at a time.
4. **A proven cause** explains every symptom and lets you reproduce the problem or make it go away. Until then, call it a hypothesis.
5. If the case matters, bring in `fde-cetico`.
6. **Fix it** with a test that failed before, in the conversation or by delegating to the `build` squad (`/fde-squad`). Applying it in production requires approval and a rollback plan.
7. Save `.fdetools/registros/documentos/YYYY-MM-DD-incident-<subject>.md`: impact, timeline, cause, evidence, fix and prevention. Record the actions.

If you get stuck, prepare the escalation: impact, steps to reproduce, what has been ruled out and the exact question.
