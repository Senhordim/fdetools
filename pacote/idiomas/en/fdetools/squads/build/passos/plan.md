Split the request into small tasks for a programmer who has not seen this conversation. Use the approved solution, if there is one in `documentos/`, and the findings from the context step.

**Tasks**, in the order they will be done, one at a time:
- Each one leaves the project working and its tests passing. Prefer one to five; one is enough if the request is small
- `titulo` (title): short, in the style of the repository's commit messages
- `descricao` (description): what to change and where, with function names and exact formats, error cases and the example in the code to follow. Do not write the whole code
- `pronto_quando` (done when): observable behavior that an automated test proves, with values
- `arquivos` (files): everything to be created or changed, including test files

**Commands**, exactly as the repository uses them:
- `testar` (test): runs every test that needs neither the network nor a credential, and fails if any of them fails. If the project has no tests, choose the simplest tool for the language, set `tem_testes` (has tests) to false and make creating the first test part of the first task
- `preparar` (prepare): installs the dependencies in a clean copy, respecting the lock file; empty if not needed. Do not install anything outside the project folder. In Python, use a `.venv` in the folder and make `testar` use it

The document, in up to one page, does not repeat the tasks: the engine adds them. Write:
1. **What will be delivered** and what changes for the people who use it
2. **Decisions** you made and why
3. **Out of scope:** what someone might expect and will not be done
4. **Risks** and how the tasks cover them

Do not add improvements the request does not ask for. Whatever depends on the person goes in `pendencias`.
