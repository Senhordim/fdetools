---
name: fde-squad
description: Runs, follows and creates squads, which are teams of agents that work in steps and stop at the person's decisions. Use when asked to run a squad (discovery, incident, build, delivery or another), to delegate a coding task end to end, to continue or approve a run, to check how it is going, to see the agents working (board), or to create a new squad.
---

The engine (`.fdetools/fde squad`) decides the order, calls the agents and keeps everything in `.fdetools/execucoes/`. You are the bridge to the person. Do not do the agents' work and do not edit `.fdetools/execucoes/`.

Start with `.fdetools/fde squad list` and `.fdetools/fde squad status`. If there is an open run, say where it stands before you start another.

## Run

1. Choose the squad with the person. A small task does not need a squad: point to the skill (`/fde-scope`, `/fde-diagnose`, `/fde-handoff`).
2. Gather the input: the request in the person's words and what they already know. Logs and other files go with `--attach`. Do not include secrets.

   If the command refuses because of **sensitive data**, nothing was sent. Say what it found and suggest `--mask`, which replaces the values with markers such as `[CPF-1]` or `[KEY-1]` and does not change the original file. Use `--accept-sensitive` only if the person asks, knowing that the value will go to the model. The same applies to `approve`, `reject` and `continue`.
3. State the squad's cost limit and, with the ok, run the command below. It takes minutes, so run it in the background and say when it stops.

   ```bash
   .fdetools/fde squad run <squad> - --attach file <<'END'
   the request, with as many lines as needed
   END
   ```

   The `-` with `<<'END'` passes the text untouched. Inside quotes, the shell would interpret `$` and backticks from pasted text.

4. Offer the board, which shows the agents working in the browser: `.fdetools/fde board`, also in the background. Pass on the address it prints. One board serves every run in the project: do not open another. It only shows; decisions are still made here.

## When it stops for a decision

1. Read the documents that the output points to.
2. Present in a few lines: the decision, what the documents say, the weak points the reviewer found and the file paths. If they are questions, ask them in the conversation.
3. **Wait for the answer. Approving and rejecting are the person's decisions:** never decide for them, not even when the result looks obvious.
4. Record it in their words: `approve --answer -` or `reject --reason -`, also with `<<'END'`. Then `continue`, also in the background. The first two ask for confirmation; that is expected.

Failure or cost limit: explain what happened and ask before you continue or raise the limit.

If the output shows a **warning** on a document, tell the person before they approve: it contains sensitive data.

## Delegate code: `build`

Gather the request and how the person will know it is done. If there is an approved scope or solution, mention it in the input. The squad starts from the last commit: say so if there are uncommitted changes that matter. Commits are unsigned and do not run the repository's hooks.

- **Approve the plan:** show the tasks and the exact commands the engine will run. It is the only stop before the code is ready.
- **Stopped by a failure:** explain the cause and propose a note. With the ok, use `continue --guidance -`, with `<<'END'`.
- **Stopped by sensitive data:** the new code seems to contain a key or a password. Show the file and the line. If it is a false alarm, `continue --accept-sensitive` clears only what was flagged; the decision is the person's.
- **Receive:** summarize what changed, what the reviewer pointed out and what to test by hand. If something is missing, `reject --reason -` creates a fix task.
- **After receiving:** the `fde/...` branch stays in the repository. Offer a push and a PR. Do it only with the ok, and write the PR without mentioning fdetools or the records.

## After an approval

Propose what to record: decisions (`.fdetools/fde decision`), actions (`.fdetools/fde action add`) and changes to `projeto.md`. Save with the ok. The approved documents are already in `.fdetools/registros/documentos/`.

## Create a squad

1. Ask what you do not know yet, one thing at a time: which work repeats, which document comes out at the end, at which points the person wants to decide.
2. Read `.fdetools/squads/discovery/` as an example, or `build/` if it will write code. Design the smallest flow that works, with three to six steps and a reviewer before each important decision. Show the steps and wait for the ok.
3. Write `.fdetools/squads/<name>/squad.json` and one `passos/<id>.md` for each agent step. The name uses only lowercase letters, numbers and hyphens.
4. Finish only when `.fdetools/fde squad validate <name>` passes.

The field names are in Portuguese. Squad fields: `nome` (name), `descricao` (description), `entrada` (the question asked to whoever runs it), `limite_usd` (cost limit), `passos` (steps) and `codigo` (`"obrigatorio"`, meaning required, if it makes no sense without code).

| Step field | Use |
|---|---|
| `id` | Name of the step |
| `agente` | Who does it: a file in `.claude/agents/`, without `.md` |
| `checkpoint` | Instead of `agente`: the question for the person |
| `depende` | Steps that must finish first. Steps that do not depend on each other run in parallel |
| `revisa` | The step this agent judges. If it rejects, the engine has the work redone |
| `requer_codigo` | Skips the step if the project has no code |
| `aceita_resposta` | In a checkpoint: the person's answer goes on to the next steps |
| `produz` | `"tarefas"`: the agent delivers a list of tasks and the commands to prepare and test |
| `para_cada` | The step that produced the tasks. The agent, `fde-programador`, does one at a time in an isolated copy, and the engine tests and commits. At most one per squad. Requires `revisor`, a checkpoint after the plan and `codigo: "obrigatorio"` |
| `revisor` | Together with `para_cada`: the agent that reviews each task |
| `publica` | In a checkpoint: `{"step": "file.md"}` copies the approved document to the records |

Each step's instructions say what to deliver, the sections, the maximum length and, for a reviewer, what leads to a rejection. Except for `fde-programador`, agents only read files: they do not run commands, do not access the internet and do not see the conversation. Reuse the `fde-*` agents; create another, with `tools: Read, Grep, Glob` and without the `fde-` prefix, only if none fits.
