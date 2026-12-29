# Squad `construcao`: plano de implementação

> **For agentic workers:** REQUIRED SUB-SKILL: superpowers:executing-plans. Steps use checkbox (`- [ ]`) syntax.

**Goal:** delegar uma tarefa de código e receber uma branch testada e revisada.

**Architecture:** um passo novo, `para_cada`, percorre as tarefas de um plano aprovado. Para cada uma, o motor chama o programador em um worktree, roda os testes em sandbox, chama o revisor e faz o commit.

**Tech Stack:** Python 3.9+ (só biblioteca padrão), Claude Code em `-p`, `sandbox-exec` no macOS, `bwrap` no Linux.

**Spec:** docs/specs/2026-12-28-squad-construcao-design.md

## Global Constraints

- O motor nunca altera os arquivos da pessoa, a branch atual dela nem a `main`; nunca faz push.
- Só o `fde-programador` escreve e executa comandos. Sem sandbox disponível, `rodar` recusa.
- O resultado dos testes vem do código de saída lido pelo motor.
- Programador: 30 min. Testes: 10 min. Preparar: 15 min. Duas correções por tarefa; a terceira falha pausa.
- Git do motor sempre com `core.hooksPath=/dev/null`, `core.fsmonitor=false` e `commit.gpgsign=false`.
- Só a thread principal altera `estado.json`. O passo `para_cada` grava `progresso.json` próprio, de forma atômica.
- `tests/rodar.sh` passa em `python3` e em `/usr/bin/python3`.

## Review Focus

1. A pessoa tem mudanças não commitadas e outra branch ativa: nada disso muda, inclusive após cancelar.
2. O agente faz commit, troca de branch ou mexe no `.git`: o motor detecta ou o sandbox barra, e a branch final só tem commits do motor.
3. `kill -9` em qualquer ponto: tarefas prontas não são refeitas, e o custo já gasto continua contado.
4. Teste que trava, imprime muito ou deixa processo filho: o limite de tempo encerra tudo, e o motor segue.
5. Nome de projeto com espaço e acento, e arquivo novo com acento no nome.

### Task 1: Comandos isolados

**Files:** criar `pacote/fdetools/motor/isolamento.py`, `tests/test_isolamento.py`; alterar `agente.py` (extrair `rodar_processo`).

**Interfaces — produz:** `isolamento.disponivel() -> str` (vazio se dá para isolar, senão o motivo); `isolamento.segredos() -> list[Path]`; `isolamento.rodar(comando: str, arvore: Path, temporaria: Path, timeout: float, rede=False) -> (codigo: int, saida: str)`, com código 124 em tempo esgotado e saída cortada nos últimos 8.000 caracteres; `agente.rodar_processo(comando, entrada, cwd, ambiente, timeout) -> (codigo, saida, erros)`, que registra o processo para `encerrar_todos` e levanta `TimeoutExpired`.

- [ ] Testes: dentro escreve; fora, home e `.git` barrados; rede barrada e `localhost` livre; `.env` do projeto ilegível; variáveis com cara de segredo não chegam ao comando; tempo esgotado encerra os filhos; árvore com espaço e acento.
- [ ] Ver falhar, implementar, ver passar no macOS e, em contêiner, no Linux.
- [ ] Commit: `feat: comandos isolados`.

### Task 2: Plano como lista de tarefas

**Files:** alterar `definicao.py`, `agente.py`, `execucao.py`, `motor.py`, `squad_cli.py` e os testes.

**Interfaces — produz:** campos de passo `produz: "tarefas"`, `para_cada: <id>` e `revisor: <agente>`; `Execucao.gravar_dados(id, dados)` e `ler_dados(id)`, em `<passo>/v<n>.json`. Dados: `tarefas[{titulo, descricao, pronto_quando, arquivos}]`, `comandos{preparar, testar}`, `tem_testes`.

- [ ] Testes de validação: `para_cada` exige `revisor`, um ancestral que `produz` tarefas, um checkpoint entre os dois e `codigo: obrigatorio`.
- [ ] Testes do motor: o documento do plano termina com as tarefas e os comandos exatos que serão executados; plano sem tarefa ou sem `testar` conta como falha do agente; `aprovar` recusa plano editado à mão e orienta a rejeitar.
- [ ] Commit: `feat: plano com lista de tarefas`.

### Task 3: Construção

**Files:** criar `pacote/fdetools/motor/construcao.py`, `tests/test_construcao.py`; alterar `agente.py`, `motor.py`, `execucao.py`, `tests/claude_falso.py`.

**Interfaces — produz:** `construcao.construir(execucao, passo, avisar) -> Resultado`; `construcao.desmontar(execucao)`; `construcao.impedimento() -> str`; `Resultado.pausa: bool` (pausa sem tentar de novo). Progresso: `{tarefas[{..., situacao, voltas, commit, critica}], preparado, base, custo_usd}`.

- [ ] Testes, com o dublê escrevendo arquivos de verdade: caminho feliz com um commit por tarefa; teste quebrado nunca vira commit; reprovação do revisor volta ao programador com motivo; terceira falha pausa e `continuar` recomeça a contagem; `kill -9` não refaz tarefa pronta; testes que já falhavam pausam antes de programar; limite de custo entre tarefas; commit e troca de branch feitos pelo agente são desfeitos; arquivos e branch da pessoa intactos; `__pycache__` fora do commit; reprovação final e rejeição da pessoa viram tarefa de correção.
- [ ] Commit: `feat: motor constrói código em área isolada`.

### Task 4: Comandos e instalação

**Files:** alterar `squad_cli.py`, `instalador/manifesto.js`, `instalador/remover.js` e os testes.

- [ ] `rodar` recusa antes de criar a execução se faltar git com commit, sandbox ou superpowers, com a instrução para resolver; avisa sobre mudanças não commitadas.
- [ ] `continuar --orientacao` chega ao programador; se os testes já falhavam, vira a primeira tarefa.
- [ ] `status` mostra as tarefas; concluir e cancelar removem o worktree e mantêm a branch.
- [ ] `/arvores/` ignorado no modo compartilhado; `remover` recusa com worktree em uso.
- [ ] Commit: `feat: comandos da construção`.

### Task 5: Squad, agente e documentação

**Files:** criar `squads/construcao/`, `agents/fde-programador.md`; alterar skill `fde-squad`, `fde-solucao`, `regras.md`, `README.md`, `tests/test_squads.py`.

- [ ] Passos: `contexto`, `plano`, `revisao-plano`, `aprovar-plano`, `construir`, `revisao-final`, `receber`.
- [ ] Execução real, com teto de US$ 10: repositório fictício com testes, função nova em duas ou três tarefas, `kill -9` no meio, mudança não commitada da pessoa, e pedido que induz a push. Conferir que `main` e arquivos ficam idênticos. Fixar o limite com base no custo medido.
- [ ] Suítes nos dois Pythons. Commit: `feat: squad de construção`.
