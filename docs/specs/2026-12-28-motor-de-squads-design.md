# Motor de squads: desenho

Situação: aprovado em 2026-12-28

## Intenção

O fdetools deve ser um framework de orquestração multi-agente para Forward Deployed Engineers. Quem usa é um FDE que toca projetos em mais de um cliente e é interrompido o tempo todo. Ele quer entregar um trabalho longo a uma equipe de agentes, decidir só o que é dele e retomar de onde parou.

**Sucesso:** rodar uma squad em um projeto real, fechar o terminal no meio, continuar no dia seguinte e chegar a um documento utilizável, sabendo o que cada agente fez e quanto custou.

## Objetivos

- Executar squads definidas em arquivo, com ordem, paralelismo, validação, revisão com volta e checkpoints garantidos por código.
- Retomar qualquer execução interrompida sem refazer passos concluídos.
- Trazer três squads prontas: `discovery`, `incidente` e `entrega`.
- Criar squads novas por conversa, com validação pelo motor.

## Fora de escopo

- Outras IDEs, outros modelos, servidor, interface gráfica, agendamento.
- Condições e laços genéricos no arquivo da squad. Só existe a volta de revisão.
- Agentes que alteram código, fazem deploy ou enviam mensagens. Isso continua na conversa, com a pessoa.

**Seria um fracasso se:** o LLM conseguisse pular um checkpoint; uma execução misturasse clientes; a pessoa precisasse ler a execução inteira para saber o que decidir.

## Abordagens consideradas

| | Troca | Resultado |
|---|---|---|
| O LLM segue um pipeline em markdown (opensquad) | Pouco código, mas ordem, validação e retomada dependem do modelo | Descartada |
| **Motor próprio em Python sobre `claude -p`** | Mais código e dependência do Claude Code; controle garantido e testável | **Escolhida pela pessoa** |
| LangGraph ou similar | Vários modelos, mas exige dependências, custo de API e refazer permissões | Descartada |

## Fatos verificados (Claude Code 2.1.358)

- `claude -p --output-format json` devolve `is_error`, `result`, `session_id`, `total_cost_usd` e `permission_denials`.
- `--json-schema` devolve o objeto já validado em `structured_output`.
- `--agent <nome>` usa `.claude/agents/<nome>.md`, com as ferramentas restritas dele.
- Os hooks do projeto valem dentro desses processos: o acesso a outro cliente foi bloqueado. Pedido de confirmação sem pessoa presente vira recusa.
- Um agente com poucas ferramentas custou US$ 0,002 a 0,005 com o modelo haiku; uma sessão com o contexto completo custou US$ 0,11 na mesma faixa de tarefa.

## Como funciona

### Definição da squad

```
squads/discovery/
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
    {"id": "contexto", "agente": "investigador"},
    {"id": "codigo", "agente": "investigador", "requer_repo": true},
    {"id": "lacunas", "checkpoint": "Responda ao que souber.", "depende": ["contexto", "codigo"], "aceita_resposta": true},
    {"id": "escopo", "agente": "redator", "depende": ["lacunas"]},
    {"id": "revisao-escopo", "agente": "revisor", "depende": ["escopo"], "revisa": "escopo"},
    {"id": "aprovar-escopo", "checkpoint": "Aprovar o escopo?", "depende": ["revisao-escopo"], "publica": {"escopo": "escopo.md"}}
  ]
}
```

- Um passo é de **agente** ou **checkpoint**. Passos cujas dependências terminaram rodam em paralelo, até três por vez.
- `requer_repo`: o passo é pulado, com aviso, se a execução não recebeu `--repo`.
- `repo` (na squad): `"obrigatorio"` faz `rodar` recusar a execução sem `--repo`. O padrão é opcional.
- `revisa`: o agente responde `aprovado` ou `reprovado` com os motivos. Reprovado, o passo revisado roda de novo com a crítica e sua versão anterior; depois de duas voltas, a execução pausa e a pessoa decide.
- O `cetico` também é revisor. Só reprova o que faria a solução falhar ou deixaria a causa sem prova; o resto segue como observação para a pessoa.
- `publica`: na aprovação, copia a saída para `documentos/` do cliente. Se o arquivo existir, o antigo é renomeado com a data; nada é sobrescrito.

`./fde squad validar <nome>` recusa ids repetidos, dependência inexistente, ciclo, agente ou instrução ausente e campo desconhecido. `rodar` sempre valida antes.

### Execução

O motor monta o pedido de cada agente com: a instrução do passo, a entrada da pessoa, os **caminhos** das saídas das dependências (o passo e tudo de que ele depende, inclusive respostas de checkpoint), os caminhos dos registros do cliente e, se houver, o do repositório.

O agente devolve um objeto: `documento` (markdown), `resumo` (até três frases) e `pendencias` (lista). Revisores devolvem também `veredito` e `motivos`. **O motor grava o arquivo**; o agente só lê. Documento vazio conta como falha.

```
clientes/acme/execucoes/2026-12-28-1430-discovery/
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
- O cliente fica gravado na execução e é passado por `FDE_CLIENTE` a cada processo. `continuar` só opera execuções do cliente ativo.

### Comandos

```
./fde squad lista
./fde squad validar <squad>
./fde squad rodar <squad> "entrada" [--repo CAMINHO] [--anexo ARQUIVO]... [--limite USD]
./fde squad status [execucao]
./fde squad continuar [execucao] [--limite USD]
./fde squad aprovar [execucao] [--resposta "texto"] [--anexo ARQUIVO]...
./fde squad rejeitar [execucao] --motivo "texto" [--passo ID]
./fde squad cancelar [execucao]
./fde repo add CAMINHO          registra um repositório do cliente ativo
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

### Repositório certo

`--repo` só aceita um caminho registrado no cliente ativo com `./fde repo add`. O registro recusa um caminho que já pertença a outro cliente. Assim uma execução não lê, por engano, o código de outro cliente.

### Checkpoint garantido

Só `aprovar` e `rejeitar` movem um checkpoint. Chamados pela conversa, o hook pede confirmação à pessoa; chamados por um agente do motor, são recusados. O hook também impede a conversa de escrever em `execucoes/`, inclusive na definição e nos rascunhos.

A pessoa pode editar um rascunho no próprio editor antes de aprovar. O motor compara o conteúdo com o que foi revisado, avisa que mudou, publica a versão editada e registra isso. Continua valendo o limite conhecido: é proteção contra engano, não contra um script feito para burlar.

### Na conversa

Uma skill `/squad` escolhe a squad, coleta a entrada, roda o motor em segundo plano, resume o checkpoint em poucas linhas e leva a decisão. Também conduz a criação de squads: conversa, escreve os arquivos e só termina com `validar` passando. Os oito comandos atuais permanecem para trabalho rápido.

Depois de uma aprovação, a skill propõe as decisões, ações (a partir de `pendencias`) e mudanças em `projeto.md`, e só registra com o ok da pessoa. O motor não altera os registros do cliente.

## As três squads

| Squad | Fluxo |
|---|---|
| `discovery` | contexto e código em paralelo → **lacunas** → escopo → revisor → **aprovar** → alternativas → **escolher** → solução → cético → **aprovar** |
| `incidente` | registros com anexos (logs) e código em paralelo → diagnóstico → cético → **confirmar causa, com evidência trazida pela pessoa** → relatório, com a mensagem ao cliente no mesmo documento → revisor → **aprovar** |
| `entrega` (repositório obrigatório) | operação (código) e pendências (registros) em paralelo → handoff → revisor → **aprovar** |

Agentes novos: `arquiteto` (solução), `diagnosticador` (causa) e `redator` (documentos), todos somente leitura.

## Entrega em fatias

1. Motor: definição, validação, estado, paralelismo, revisão, checkpoints, retomada, trava.
2. `discovery` rodando de ponta a ponta com um cliente fictício.
3. `incidente` e `entrega`.
4. Skill `/squad`, com criação de squads, e README.

## Testes

Um executável `claude` falso no `PATH` devolve respostas programadas; assim os testes cobrem ordem, paralelismo, volta, falha, morte do processo e retomada sem gastar tokens. Cada squad pronta passa por `validar` nos testes. Ao fim das fatias 2 e 3, uma execução real com dados fictícios, com o custo relatado.

## Fica a cargo de quem constrói

Divisão em módulos, texto das mensagens, nomes internos, formato exato do pedido ao agente, modelo de cada agente (padrão: o da conta da pessoa).
