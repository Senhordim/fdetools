# fdetools instalável com motor de squads: desenho

Situação: aprovado em 2026-12-28, incluindo a instalação por projeto.

## Intenção

O fdetools deve ser um framework de orquestração multi-agente para Forward Deployed Engineers. Quem usa é um FDE que toca projetos em mais de um cliente e é interrompido o tempo todo. Ele quer instalar a equipe com um comando, em um projeto existente ou em uma pasta vazia, entregar um trabalho longo a uma equipe de agentes, decidir só o que é dele e retomar de onde parou.

**Sucesso:** rodar `npx fdetools init` em um projeto real sem que nada apareça no `git status`, rodar uma squad, fechar o terminal no meio, continuar no dia seguinte e chegar a um documento utilizável, sabendo o que cada agente fez e quanto custou.

## Objetivos

- Instalar, atualizar e remover com um comando, sem alterar arquivos versionados do projeto.
- Executar squads definidas em arquivo, com ordem, paralelismo, validação, revisão com volta e checkpoints garantidos por código.
- Retomar qualquer execução interrompida sem refazer passos concluídos.
- Trazer três squads prontas: `discovery`, `incidente` e `entrega`.
- Criar squads novas por conversa, com validação pelo motor.

## Fora de escopo

- Outras IDEs, outros modelos, servidor, interface gráfica, agendamento, Windows sem WSL.
- Visão conjunta de vários projetos. Pode voltar depois, só com contagens.
- Publicação no npm. Até lá, `npx github:Senhordim/fdetools init`.
- Condições e laços genéricos no arquivo da squad. Só existe a volta de revisão.
- Agentes que alteram código, fazem deploy ou enviam mensagens. Isso continua na conversa, com a pessoa.

**Seria um fracasso se:** o LLM conseguisse pular um checkpoint; registros internos fossem parar no repositório do cliente; o `init` ou o `update` estragasse um arquivo da pessoa; a pessoa precisasse ler a execução inteira para saber o que decidir.

## Abordagens consideradas

| | Troca | Resultado |
|---|---|---|
| O LLM segue um pipeline em markdown (opensquad) | Pouco código, mas ordem, validação e retomada dependem do modelo | Descartada |
| **Motor próprio em Python sobre `claude -p`** | Mais código e dependência do Claude Code; controle garantido e testável | **Escolhida pela pessoa** |
| LangGraph ou similar | Vários modelos, mas exige dependências, custo de API e refazer permissões | Descartada |

**Onde instalar.** Antes, uma pasta central guardava todos os clientes, com cliente ativo e uma trava entre eles. **Escolhido pela pessoa:** uma instalação por projeto. A separação passa a vir das próprias pastas, e o código fica ao lado dos registros. Em troca, perde-se a visão conjunta.

## Fatos verificados (Claude Code 2.1.358)

- `claude -p --output-format json` devolve `is_error`, `result`, `session_id`, `total_cost_usd` e `permission_denials`.
- `--json-schema` devolve o objeto já validado em `structured_output`.
- `--agent <nome>` usa `.claude/agents/<nome>.md`, com as ferramentas restritas dele.
- Hooks em `.claude/settings.local.json` valem nesses processos com `--setting-sources project,local`. Só com `project`, a trava não roda.
- `.claude/rules/` e `CLAUDE.local.md` não chegaram ao modelo no teste; o texto impresso por um hook `SessionStart` chegou.
- Uma busca na raiz do projeto ignora `.fdetools/`; com o caminho explícito, encontra. Por isso os agentes recebem os caminhos.
- Skills e agentes excluídos do git continuam disponíveis no Claude Code.
- Pedido de confirmação sem pessoa presente vira recusa.
- Um agente com poucas ferramentas custou US$ 0,002 a 0,005 com o modelo haiku; uma sessão com o contexto completo custou US$ 0,11 na mesma faixa de tarefa.

## Instalação

```
acme-api/
  src/ ...                      intocado
  .fdetools/
    fde                         CLI
    motor/  modelos/  regras.md
    squads/                     prontas e criadas pela pessoa
    registros/                  projeto.md, acoes.md, decisoes.md, reunioes/, documentos/
    execucoes/
    manifesto.json              versão, modo e hash de cada arquivo instalado
    .gitignore                  "*"
  .claude/skills/fde-*/         /fde-inicio, /fde-dia, /fde-squad...
  .claude/agents/fde-*.md
  .claude/settings.local.json   hooks e permissões, mesclados
```

O prefixo `fde-` evita conflito com skills e agentes do projeto.

| Comando | O que faz |
|---|---|
| `npx fdetools init` | Instala no diretório atual, com código ou vazio |
| `npx fdetools init --compartilhar` | Versiona motor, squads, skills, agentes e hooks (`settings.json`) para a equipe |
| `npx fdetools update` | Atualiza os arquivos instalados |
| `npx fdetools remover` | Retira o que instalou, inclusive os hooks; mantém registros, execuções e squads da pessoa |

- **Invisível por padrão:** `.fdetools/.gitignore` com `*` protege os registros mesmo que o git só seja iniciado depois. Skills, agentes e configuração local entram em `.git/info/exclude`, em um bloco marcado.
- **Compartilhado:** `.fdetools/.gitignore` ignora só `registros/` e `execucoes/`. Eles nunca são versionados.
- **Tudo ou nada:** o `init` verifica tudo antes de escrever. Ele para, sem alterar nada, se faltar Python 3.9+, se já houver instalação, se um caminho `fde-*` existir, se o JSON de configuração for inválido, se o projeto versiona `settings.local.json` (o modo padrão o alteraria; sugere `--compartilhar`), ou se a pasta for a home ou uma subpasta de um repositório git (indica a raiz).
- **Configuração:** a mesclagem só acrescenta; as chaves da pessoa ficam como estão. Antes da primeira alteração, é guardada uma cópia em `.fdetools/`.
- **Atualização:** arquivo que a pessoa não mudou é trocado. Se ela mudou, o dela fica e o novo é gravado ao lado como `.novo`, com aviso. Registros e execuções nunca são tocados.
- O instalador é em Node, sem dependências; o resto é Python. Falta do Claude Code gera aviso, não impede.

**Começo:** `/fde-inicio` substitui `/cliente`. Se houver código, o investigador o lê e propõe o contexto do projeto. Em pasta vazia, parte da ideia da pessoa e sugere a squad `discovery`.

**Sai do que existe hoje:** `clientes/`, cliente ativo, `FDE_CLIENTE`, os comandos `novo`, `usar`, `ativo` e `lista`, e a trava entre clientes. Não há dados a migrar. A trava de ações de risco (push, deploy, escrita em banco, envio por MCP) fica e passa a valer em todas as conversas do projeto.

## Como funciona

### Definição da squad

```
.fdetools/squads/discovery/
  squad.json          passos e dependências
  passos/escopo.md    instrução de cada passo de agente
```

JSON, porque o Python 3.9 do macOS lê JSON sem dependências. Os agentes ficam em `.claude/agents/`, compartilhados entre squads e comandos.

```json
{
  "nome": "Discovery",
  "descricao": "Do pedido vago ao escopo e à solução aprovados",
  "entrada": "Qual foi o pedido do cliente?",
  "limite_usd": 5,
  "passos": [
    {"id": "contexto", "agente": "fde-investigador"},
    {"id": "codigo", "agente": "fde-investigador", "requer_codigo": true},
    {"id": "lacunas", "checkpoint": "Responda ao que souber.", "depende": ["contexto", "codigo"], "aceita_resposta": true},
    {"id": "escopo", "agente": "fde-redator", "depende": ["lacunas"]},
    {"id": "revisao-escopo", "agente": "fde-revisor", "depende": ["escopo"], "revisa": "escopo"},
    {"id": "aprovar-escopo", "checkpoint": "Aprovar o escopo?", "depende": ["revisao-escopo"], "publica": {"escopo": "escopo.md"}}
  ]
}
```

- Um passo é de **agente** ou **checkpoint**. Passos cujas dependências terminaram rodam em paralelo, até três por vez.
- `requer_codigo`: o passo é pulado, com aviso, se o projeto não tem nenhum arquivo além do fdetools, da configuração do Claude e do git.
- `codigo` (na squad): `"obrigatorio"` faz `rodar` recusar um projeto sem código. O padrão é opcional.
- `revisa`: o agente responde `aprovado` ou `reprovado` com os motivos. Reprovado, o passo revisado roda de novo com a crítica e sua versão anterior; depois de duas voltas, a execução pausa e a pessoa decide.
- O `cetico` também é revisor. Só reprova o que faria a solução falhar ou deixaria a causa sem prova; o resto segue como observação para a pessoa.
- `publica`: na aprovação, copia a saída para `registros/documentos/`. Se o arquivo existir, o antigo é renomeado com a data; nada é sobrescrito.

`.fdetools/fde squad validar <nome>` recusa ids repetidos, dependência inexistente, ciclo, agente ou instrução ausente e campo desconhecido. `rodar` sempre valida antes.

### Execução

O motor monta o pedido de cada agente com: a instrução do passo, a entrada da pessoa, os **caminhos** das saídas das dependências (o passo e tudo de que ele depende, inclusive respostas de checkpoint), os caminhos dos registros, a raiz do projeto e as regras de `regras.md`.

O agente devolve um objeto: `documento` (markdown), `resumo` (até três frases) e `pendencias` (lista). Revisores devolvem também `veredito` e `motivos`. **O motor grava o arquivo**; o agente só lê. Documento vazio conta como falha.

```
.fdetools/execucoes/2026-12-28-1430-discovery/
  estado.json         fonte da verdade
  definicao.json      cópia da squad; editar a squad não afeta a execução em curso
  anexos/             cópias de logs e evidências trazidos pela pessoa
  contexto/v1.md
  escopo/v1.md  v2.md
```

- `estado.json` guarda situação, tentativas, versão, custo, horário e `session_id` de cada passo. É gravado de forma atômica a cada mudança.
- Falha técnica (erro, tempo acima de 10 minutos, saída inválida): uma nova tentativa automática; depois a execução pausa com a mensagem. Os outros passos em andamento terminam antes.
- Ao chegar a `limite_usd`, nenhum passo novo começa e a execução pausa. O limite é conferido entre passos, portanto pode ser ultrapassado pelo que já estava rodando.
- Passo que estava rodando quando o processo morreu volta a pendente no `continuar`. Uma trava com o PID impede dois motores na mesma execução.
- Os agentes não leem `.env` nem chaves privadas.

### Comandos

```
.fdetools/fde squad lista
.fdetools/fde squad validar <squad>
.fdetools/fde squad rodar <squad> "entrada" [--anexo ARQUIVO]... [--limite USD]
.fdetools/fde squad status [execucao]
.fdetools/fde squad continuar [execucao] [--limite USD]
.fdetools/fde squad aprovar [execucao] [--resposta "texto"] [--anexo ARQUIVO]...
.fdetools/fde squad rejeitar [execucao] --motivo "texto" [--passo ID]
.fdetools/fde squad cancelar [execucao]
```

Sem `execucao`, vale a única não terminada; se houver mais de uma, o comando lista e pede a escolha. `rodar` e `continuar` seguem até um checkpoint, uma pausa ou o fim, e terminam dizendo o que a pessoa precisa decidir, com os caminhos dos arquivos.

`aprovar` e `rejeitar` só registram a decisão, na hora; quem segue a execução é `continuar`.

`rejeitar` refaz o passo de agente não revisor mais próximo antes do checkpoint, com o motivo; o que depende dele volta a pendente. Se houver mais de um candidato, exige `--passo`. Rejeição humana zera a contagem de voltas.

**Como sair de cada pausa:**

| Pausa | Saída |
|---|---|
| Checkpoint | `aprovar` ou `rejeitar` |
| Duas voltas de revisão esgotadas | `aprovar` aceita como está e registra a ressalva; `rejeitar` dá nova rodada |
| Limite de custo | `continuar --limite` com valor maior |
| Falha técnica | `continuar` tenta de novo |

### Checkpoint garantido

Só `aprovar` e `rejeitar` movem um checkpoint. Chamados pela conversa, o hook pede confirmação à pessoa; chamados por um agente do motor, são recusados. O hook também impede a conversa de escrever em `execucoes/`, inclusive na definição e nos rascunhos.

A pessoa pode editar um rascunho no próprio editor antes de aprovar. O motor compara o conteúdo com o que foi revisado, avisa que mudou, publica a versão editada e registra isso. Continua valendo o limite conhecido: é proteção contra engano, não contra um script feito para burlar.

### Na conversa

Uma skill `/fde-squad` escolhe a squad, coleta a entrada, roda o motor em segundo plano, resume o checkpoint em poucas linhas e leva a decisão. Também conduz a criação de squads: conversa, escreve os arquivos e só termina com `validar` passando. Os comandos rápidos atuais permanecem para trabalho rápido.

Depois de uma aprovação, a skill propõe as decisões, ações (a partir de `pendencias`) e mudanças em `projeto.md`, e só registra com o ok da pessoa. O motor só acrescenta documentos aprovados em `registros/documentos/`; não altera os outros registros.

## As três squads

| Squad | Fluxo |
|---|---|
| `discovery` | contexto e código em paralelo → **lacunas** → escopo → revisor → **aprovar** → alternativas → **escolher** → solução → cético → **aprovar** |
| `incidente` | registros com anexos (logs) e código em paralelo → diagnóstico → cético → **confirmar causa, com evidência trazida pela pessoa** → relatório, com a mensagem ao cliente no mesmo documento → revisor → **aprovar** |
| `entrega` (código obrigatório) | operação (código) e pendências (registros) em paralelo → handoff → revisor → **aprovar** |

Agentes novos: `fde-arquiteto` (solução), `fde-diagnosticador` (causa) e `fde-redator` (documentos), todos somente leitura.

## Entrega em fatias

1. Pacote instalável: `init`, `update`, `remover` e o conteúdo atual adaptado a um projeto.
2. Motor: definição, validação, estado, paralelismo, revisão, checkpoints, retomada, travas.
3. `discovery` de ponta a ponta, em projeto com código e em pasta vazia.
4. `incidente` e `entrega`.
5. Skill `/fde-squad`, com criação de squads, e README.

## Testes

Um executável `claude` falso no `PATH` devolve respostas programadas; assim os testes cobrem ordem, paralelismo, volta, falha, morte do processo e retomada sem gastar tokens. Cada squad pronta passa por `validar` nos testes. O instalador é testado em repositórios git temporários, comparando o projeto antes e depois. Ao fim das fatias 3 e 4, uma execução real com dados fictícios, com o custo relatado.

## Fica a cargo de quem constrói

Divisão em módulos, texto das mensagens, nomes internos, formato exato do pedido ao agente, modelo de cada agente (padrão: o da conta da pessoa).
