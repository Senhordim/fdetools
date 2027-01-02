# fdetools

**English** · [Português](README.pt-BR.md)

[![MIT license](https://img.shields.io/badge/license-MIT-blue)](LICENSE)
![Node 20+](https://img.shields.io/badge/node-20%2B-339933)
![Python 3.9+](https://img.shields.io/badge/python-3.9%2B-3776AB)

**Teams of agents for the daily work of a Forward Deployed Engineer (FDE), inside your project and Claude Code.**

An FDE works side by side with the client: understands a vague request, designs the solution, builds it, investigates what broke and hands it over for someone else to operate. fdetools gives each of these stages a team of agents, the **squad**. The agents gather, write and review; the decisions are still yours.

- **You decide.** The squad stops at the important points and waits for your approval.
- **All work is reviewed.** One agent produces and another looks for flaws before it reaches you.
- **Nothing is lost.** Every step is saved: close the terminal and continue later.
- **Discreet in the client's repository.** By default, the installation does not show up in `git status`.

**First time here?** The [practical guide in PDF](docs/fdetools-guide.pdf) teaches step by step, with examples and exercises, in 13 pages.

## Contents

- [Quick start](#quick-start)
- [How it works](#how-it-works)
- [Squads](#squads)
- [Delegate code](#delegate-code)
- [Everyday commands](#everyday-commands)
- [Create a squad](#create-a-squad)
- [Reference](#reference)
- [Security and privacy](#security-and-privacy)
- [Troubleshooting](#troubleshooting)
- [Development](#development)

## Quick start

### 1. Check the requirements

- macOS or Linux (on Windows, use WSL)
- [Claude Code](https://claude.com/claude-code), already logged in
- Node 20 or newer
- Python 3.9 or newer

The squad that writes code has [its own requirements](#requirements).

### 2. Install it in the project

At the root of the project, with code or still empty:

```bash
npx github:Senhordim/fdetools init
```

Messages, skills and squads come in English or Portuguese, following your system's language. To choose, use `init --lang en` or `init --lang pt-BR`. The commands are always in English.

### 3. Introduce the project

Open Claude Code in the same folder:

```bash
claude
```

Accept the trust prompt for the folder, because the safety guards depend on it. Then type:

```text
/fde-start
```

Claude reads what is already there, records the context and shows what is still unknown.

### 4. Run the first squad

Ask in the conversation, in your own words:

> Run discovery for this request: the client wants "a dashboard to track deliveries".

Claude states the cost limit, waits for your ok and tells you when there is something to decide.

## How it works

```mermaid
flowchart LR
    P([Your request]) --> A[Agent produces]
    A --> R{Reviewer approves?}
    R -- no --> A
    R -- yes --> C{You approve?}
    C -- no, with the reason --> A
    C -- yes --> S([Next step<br/>or final document])
```

| Term | What it is |
|---|---|
| **Squad** | A workflow in steps, with agents and decision points |
| **Agent** | A call to Claude Code with a defined role, such as investigator, writer or reviewer |
| **Checkpoint** | The point where the squad stops and asks you for a decision |
| **Run** | One pass of the squad for one request, saved to disk |
| **Engine** | The program that decides the order, calls the agents, controls the cost and keeps the results |
| **Records** | The project's memory: context, actions, decisions, meetings and approved documents |

The engine runs steps that do not depend on each other in parallel. When a reviewer rejects something, the work goes back with the reasons. After two fixes without approval, the decision is yours.

## Squads

| Squad | Starting point | Result | What you decide | Default limit |
|---|---|---|---|---|
| `discovery` | Vague client request | Scope and solution | Answer the gaps, approve the scope, choose the option, approve the solution | US$ 5 |
| `incident` | Symptom and logs | Cause, report and message to the client | Check the cause, approve the report | US$ 4 |
| `build` | Coding task | Tested and reviewed branch | Approve the plan, receive the branch | US$ 10 |
| `delivery` | Finished project | Handoff for whoever will operate it | Approve the handoff | US$ 4 |

Approved documents go to `.fdetools/registros/documentos/`.

### Example in the terminal

In the conversation, Claude takes care of these commands. You can also use them directly:

```bash
# 1. Start, with the logs attached
.fdetools/fde squad run incident "Orders disappeared on Friday night" --attach app.log

# 2. The squad stops and says what to read. Answer the checkpoint's question
.fdetools/fde squad approve --answer "Confirmed: the query returned 140 orders"

# 3. Go on to the next decision
.fdetools/fde squad continue

# 4. Not happy with the report? Send it back with the reason and continue
.fdetools/fde squad reject --reason "The financial impact is missing"
.fdetools/fde squad continue
```

`approve` and `reject` only record the decision. What resumes the work is `continue`.

### Watch the agents work

```bash
.fdetools/fde board
```

The board opens a page in the browser and updates itself. It shows:

- who is working, who is waiting and who is done, with time and cost;
- in `build`, the current task and phase: coding, testing or reviewing;
- when the squad has stopped, why, and the command to go on.

Click a step to see its summary and open points. The board only shows: you still approve and send back in the conversation or in the terminal. `Ctrl+C` closes the board, and the squads keep running.

### How much it costs

One test run of each squad, in small projects, in December 2026:

| Squad | Cost | Agent time | Note |
|---|---|---|---|
| `discovery` | US$ 2.32 | 6 min | One scope redone |
| `incident` | US$ 1.52 | 4 min | |
| `build` | about US$ 2.75 | 8 min | Three small tasks |
| `delivery` | US$ 1.09 | 3 min | |

Larger projects cost more. Change the limit of a run with `--limit`. It is checked between agent calls, so the last one may go over it. If you interrupt the run or an agent times out (10 minutes; 30 for the programmer), what it spent is not counted.

## Delegate code

The `build` squad takes a task and returns a finished branch. Say what to do and how to know it is ready:

```bash
.fdetools/fde squad run build "Export the report as CSV. Done when it opens in Excel with accents"
```

### What happens

1. **Plan.** The agents read the code and propose the tasks and the commands to prepare and test.
2. **Your approval.** You check the tasks and the exact commands.
3. **Build.** For each task, one agent codes with tests, the engine runs the tests, another agent reviews and the engine commits.
4. **Final review.** An agent checks the whole change against the request.
5. **Delivery.** You receive the `fde/...` branch or send it back with what is missing.

The work happens in a separate copy, starting from your last commit. Your files and your branch are not touched, and **nothing is pushed**: push and PR are up to you. Commits are in your name, unsigned and without running the repository's hooks.

If the build stops, you can send the programmer a note:

```bash
.fdetools/fde squad continue --guidance "Use the existing format_date function"
```

### Requirements

- A git repository with at least one commit
- The [superpowers](https://github.com/obra/superpowers) plugin, whose method the agents follow:

  ```bash
  claude plugin install superpowers@claude-plugins-official
  ```

- On Linux, `bubblewrap` and `socat`

### What does not work yet

- Tests that depend on the network, Docker or an external database
- Submodules: they arrive empty in the working copy
- Private dependencies downloaded over SSH or with `.netrc`

Maven, Gradle, pnpm and Bundler may fail if they write outside the project folder.

## Everyday commands

For smaller tasks, use a skill in the Claude Code conversation:

| When | Command |
|---|---|
| A new project comes in | `/fde-start` |
| Start or end of the day | `/fde-day` |
| Before or after a meeting | `/fde-meeting` |
| The client asked for something vague or new | `/fde-scope` |
| Time to design how to solve it | `/fde-solution` |
| Something broke | `/fde-diagnose` |
| You need to give an update | `/fde-status-update` |
| You are handing over or going on vacation | `/fde-handoff` |
| Run, follow or create squads | `/fde-squad` |

To follow the squads in the browser, run `.fdetools/fde board` in the terminal.

## Create a squad

The easiest way is to ask: "create a squad to prepare the weekly meeting". Claude asks what is missing, writes the files and validates them.

To do it by hand, create a folder in `.fdetools/squads/`:

```text
.fdetools/squads/weekly-meeting/
├── squad.json
└── passos/
    ├── research.md
    ├── agenda.md
    └── review.md
```

`squad.json` describes the flow. The field names are in Portuguese:

```json
{
  "nome": "Weekly meeting",
  "descricao": "Agenda for the weekly meeting with the client",
  "entrada": "When is the meeting, and what worries you?",
  "limite_usd": 2,
  "passos": [
    {"id": "research", "agente": "fde-investigador"},
    {"id": "agenda", "agente": "fde-redator", "depende": ["research"]},
    {"id": "review", "agente": "fde-revisor", "depende": ["agenda"], "revisa": "agenda"},
    {"id": "approve", "checkpoint": "Approve the agenda?", "depende": ["review"], "publica": {"agenda": "agenda.md"}}
  ]
}
```

| Field | Meaning |
|---|---|
| `nome`, `descricao` | Name and description |
| `entrada` | The question asked to whoever runs the squad |
| `limite_usd` | Cost limit, in dollars |
| `passos` | Steps |
| `agente` | The agent that does the step |
| `depende` | Steps that must finish first |
| `revisa` | The step this agent reviews |
| `publica` | The approved document to copy to the records |

Each agent step has a file with its instructions: what to deliver, in which format and, for a reviewer, what leads to a rejection. Checkpoints do not need a file. At the end, validate it:

```bash
.fdetools/fde squad validate weekly-meeting
```

All the fields are in the [`fde-squad` skill](pacote/idiomas/en/claude/skills/fde-squad/SKILL.md#create-a-squad). Updates to fdetools do not touch the squads you created.

## Reference

### Installation

They all start with `npx github:Senhordim/fdetools`:

| Command | What it does |
|---|---|
| `init` | Installs it just for you, outside git |
| `init --shared` | Installs it to be versioned with the team. Records and runs stay on your machine only |
| `init --lang en` | Installs it in English. With `pt-BR`, in Portuguese |
| `update` | Updates it. What you changed is kept, and the new version goes next to it, ending in `.novo` ("new"). Accepts `--lang` to switch languages |
| `remove` | Uninstalls it. Records, runs and your own squads stay |

### Names up to version 0.2.0

The commands used to be in Portuguese. In the terminal, the old ones still work, such as `squad rodar` and `--anexo`. When you run `update`, skills and squads get their new names: `/fde-dia` becomes `/fde-day` and the `incidente` squad becomes `incident`. Open runs continue.

An existing installation stays in Portuguese. To switch it, run `update --lang en`. Your records are not translated, and a squad you customized stays as it was.

### Squads in the terminal

They all start with `.fdetools/fde squad`:

| Command | What it does |
|---|---|
| `list` | Shows the available squads |
| `run <squad> "request"` | Starts a run. Accepts `--attach` and `--limit` |
| `status` | Shows the steps, the cost and the next decision |
| `approve` | Approves what is waiting. Accepts `--answer` and `--attach` |
| `reject --reason "..."` | Sends the work back to be fixed |
| `continue` | Picks up where it stopped. Accepts `--limit` and `--guidance` |
| `cancel` | Ends the run and keeps the files |
| `validate <squad>` | Checks a squad definition |

`run`, `approve`, `reject` and `continue` also accept `--mask` or `--accept-sensitive`, for when there is [sensitive data](#sensitive-data).

With more than one open run, give the id shown when it started: `.fdetools/fde squad status <id>`.

The board is a separate command: `.fdetools/fde board`. It accepts `--port N` and `--no-open`, which only prints the address.

### Actions and decisions

```bash
.fdetools/fde summary   # actions by due date and pending access
.fdetools/fde action add "Send the contract" --owner Ana --due 2027-01-15
.fdetools/fde action done A-001
.fdetools/fde decision "Use the existing API" --reason "Avoids a new service" --by "Ana"
```

The summary also follows up on the access you are still waiting for from the client. It comes from the table of systems in `.fdetools/registros/projeto.md`, which `/fde-start` helps you fill in:

| System | What it is for | Owner | Access | Since | Personal data |
|---|---|---|---|---|---|
| Orders API | Delivery status | Ana | pending | 2027-01-05 | yes |

`Access` can be `approved`, `pending`, `denied` or `to be confirmed`.

### Where everything is

Folder and file names are in Portuguese in every installation:

```text
.fdetools/
├── registros/     records: context, actions, decisions, meetings and approved documents
├── execucoes/     runs: everything each squad produced
├── squads/        ready-made squads and your own
├── arvores/       working copies of the builds in progress
└── motor/         engine: the program that runs the squads
.claude/
├── skills/fde-*   conversation commands
└── agents/fde-*   the agents' roles
```

The agents' names are also in Portuguese: `fde-investigador` (investigator), `fde-redator` (writer), `fde-arquiteto` (architect), `fde-diagnosticador` (diagnostician), `fde-cetico` (skeptic), `fde-revisor` (reviewer) and `fde-programador` (programmer).

## Security and privacy

### Your data

- What the agents read is sent to the model. **Make sure the client's contract allows it.**
- Records and runs stay on your machine only, with **no backup**. The command `git clean -fdx` deletes everything.
- The board only answers on your machine, at `127.0.0.1`, and loads nothing from the internet.
- Do not put passwords or tokens in requests, attachments or records.

### Sensitive data

Before sending a request, an answer or an attachment, the engine looks for keys of known services, private keys, passwords in URLs, CPF (the Brazilian ID number) and card numbers. If it finds any, it stops and shows the type and the line, never the value:

```text
Error: there is sensitive data, and nothing was sent.
  app.log, line 12: AWS key
  app.log, lines 12, 40 and 31 more: CPF (Brazilian ID number)
```

| To go on | What happens |
|---|---|
| `--mask` | Replaces the values, and also emails, with markers such as `[CPF-1]` or `[KEY-1]`. The same customer keeps the same marker in that command. The original file does not change |
| `--accept-sensitive` | Sends it as it is. In the conversation, Claude needs your confirmation |

In `build`, a key in the new code sends the task back before the commit. CPF and card numbers only produce a warning in the report, because tests often use made-up ones. The report also lists the files that are not text. If a document waiting for your approval has any of this data, the squad warns you.

**The detector reduces mistakes, but it does not guarantee that a text is clean.** It does not check:

- what you paste directly into the conversation, which has already been sent to the model;
- the project files the agents read;
- PDFs, spreadsheets, images and compressed files, which go through with a warning;
- names, addresses, phone numbers, loose or local-server passwords, ID numbers from other countries, and CPF or card numbers without punctuation and without the word "cpf" or "card" nearby.

### What the agents can do

| Who | Permissions |
|---|---|
| Squad agents | Only read files. They do not run commands or access the internet |
| The `build` programmer | Edits and runs commands in an isolated copy, without network and without the known credentials |
| Claude in the conversation | Follows Claude Code's permissions, with a guard that asks for confirmation before a push, a deploy, a database write or sending data through MCP |

The isolation in `build` hides `.env` files, SSH keys, cloud credentials and environment variables that look like secrets. Writing is limited to the copy and to temporary folders.

**Read the prepare command before you approve the plan.** It installs the dependencies and, for that, uses the network and can read `~/.npmrc` and `~/.pypirc`.

The conversation guard also keeps Claude from changing the runs and asks for your confirmation to approve a step. **It prevents mistakes; it is not a sandbox.**

## Troubleshooting

| Situation | What to do |
|---|---|
| The terminal closed halfway | `.fdetools/fde squad continue`. Everything that finished is saved |
| The squad stopped at the cost limit | `.fdetools/fde squad continue --limit 15`, with the new total |
| "The tests already fail before any change" | They run without network and without credentials. If they depend on those, start again and say in the request which tests to run. If it is a defect, fix it first or use `--guidance` to make the fix the first task |
| "Command isolation does not work here" | The system refused the isolation, which is common inside containers. Run it directly on the machine |
| "There is sensitive data, and nothing was sent" | Repeat with `--mask` or remove the data. See [Sensitive data](#sensitive-data) |
| The build did not see a change of yours | It starts from the last commit. Commit and start again |
| `.novo` files appeared after an update | You had changed the originals. Compare them, merge what you want and delete the `.novo` files |

Still stuck? [Open an issue](https://github.com/Senhordim/fdetools/issues), without client data.

## Development

```bash
git clone https://github.com/Senhordim/fdetools.git
cd fdetools
tests/rodar.sh                          # all the suites
PYTHON=/usr/bin/python3 tests/rodar.sh  # with another Python
```

| Folder | Content |
|---|---|
| `instalador/` | What `npx` runs, in Node |
| `pacote/` | What is copied into the project |
| `pacote/idiomas/` | Skills, agents, squads, rules and templates in each language |
| `pacote/fdetools/motor/` | The engine, in Python with no dependencies |
| `docs/` | Designs and plans of the main parts |
| `docs/guia/` | The source of the PDF guide. Edit `guia.pt-BR.html` and `guia.en.html` and run `docs/guia/gerar.sh`, with Chrome installed |
| `tests/` | Tests, with a stand-in for Claude that costs nothing |

The code, its comments and the design documents are in Portuguese. Messages are written in Portuguese in the code, and their English versions are in `pacote/fdetools/motor/en.json` and `instalador/en.json`. The tests fail if one is missing. Issues and pull requests are welcome in either language.

## Credits

Inspired by [opensquad](https://github.com/renatoasse/opensquad); no code was copied. The `build` squad uses the [superpowers](https://github.com/obra/superpowers) method.

## License

[MIT](LICENSE)
