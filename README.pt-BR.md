# fdetools

[English](README.md) · **Português**

[![Licença MIT](https://img.shields.io/badge/licen%C3%A7a-MIT-blue)](LICENSE)
![Node 20+](https://img.shields.io/badge/node-20%2B-339933)
![Python 3.9+](https://img.shields.io/badge/python-3.9%2B-3776AB)

**Equipes de agentes para o dia a dia de um Forward Deployed Engineer (FDE), dentro do seu projeto e do Claude Code.**

O FDE trabalha junto do cliente: entende um pedido vago, desenha a solução, constrói, investiga o que quebrou e entrega para outra pessoa operar. O fdetools dá a cada uma dessas etapas uma equipe de agentes, a **squad**. Os agentes levantam, escrevem e revisam; as decisões continuam suas.

- **Você decide.** A squad para nos pontos importantes e espera a sua aprovação.
- **Todo trabalho é revisado.** Um agente produz e outro procura falhas antes de chegar a você.
- **Nada se perde.** Cada etapa fica gravada: feche o terminal e continue depois.
- **Discreto no repositório do cliente.** Por padrão, a instalação não aparece no `git status`.

**Primeira vez aqui?** O [guia prático em PDF](docs/guia-fdetools.pdf) ensina passo a passo, com exemplos e exercícios, em 13 páginas.

## Sumário

- [Início rápido](#início-rápido)
- [Como funciona](#como-funciona)
- [Squads](#squads)
- [Delegar código](#delegar-código)
- [Comandos do dia a dia](#comandos-do-dia-a-dia)
- [Criar uma squad](#criar-uma-squad)
- [Referência](#referência)
- [Segurança e privacidade](#segurança-e-privacidade)
- [Solução de problemas](#solução-de-problemas)
- [Desenvolvimento](#desenvolvimento)

## Início rápido

### 1. Confira os requisitos

- macOS ou Linux (no Windows, use o WSL)
- [Claude Code](https://claude.com/claude-code), já com login feito
- Node 20 ou mais novo
- Python 3.9 ou mais novo

A squad que escreve código tem [requisitos próprios](#requisitos).

### 2. Instale no projeto

Na raiz do projeto, com código ou ainda vazio:

```bash
npx github:Senhordim/fdetools init
```

As mensagens, skills e squads vêm em português ou em inglês, conforme o idioma do sistema. Para escolher, use `init --lang pt-BR` ou `init --lang en`. Os comandos são sempre em inglês.

### 3. Apresente o projeto

Abra o Claude Code na mesma pasta:

```bash
claude
```

Aceite a confiança na pasta, porque as travas de segurança dependem disso. Depois, digite:

```text
/fde-start
```

O Claude lê o que já existe, registra o contexto e mostra o que falta saber.

### 4. Rode a primeira squad

Peça na conversa, com as suas palavras:

> Roda a discovery para este pedido: o cliente quer "um painel para acompanhar as entregas".

O Claude informa o limite de custo, espera o seu ok e avisa quando houver algo para você decidir.

## Como funciona

```mermaid
flowchart LR
    P([Seu pedido]) --> A[Agente produz]
    A --> R{Revisor aprova?}
    R -- não --> A
    R -- sim --> C{Você aprova?}
    C -- não, com o motivo --> A
    C -- sim --> S([Próxima etapa<br/>ou documento final])
```

| Termo | O que é |
|---|---|
| **Squad** | Um fluxo de trabalho em etapas, com agentes e pontos de decisão |
| **Agente** | Uma chamada ao Claude Code com um papel definido, como investigador, redator ou revisor |
| **Checkpoint** | O ponto em que a squad para e pede uma decisão sua |
| **Execução** | Uma rodada da squad para um pedido, gravada em disco |
| **Motor** | O programa que decide a ordem, chama os agentes, controla o custo e guarda o resultado |
| **Registros** | A memória do projeto: contexto, ações, decisões, reuniões e documentos aprovados |

O motor roda em paralelo as etapas que não dependem umas das outras. Quando um revisor reprova, o trabalho volta com os motivos. Depois de duas correções sem aprovação, a decisão passa para você.

## Squads

| Squad | Ponto de partida | Resultado | O que você decide | Limite padrão |
|---|---|---|---|---|
| `discovery` | Pedido vago do cliente | Escopo e solução | Responder às lacunas, aprovar o escopo, escolher a alternativa, aprovar a solução | US$ 5 |
| `incident` | Sintoma e logs | Causa, relatório e mensagem ao cliente | Verificar a causa, aprovar o relatório | US$ 4 |
| `build` | Tarefa de código | Branch testada e revisada | Aprovar o plano, receber a branch | US$ 10 |
| `delivery` | Projeto pronto | Handoff para quem vai operar | Aprovar o handoff | US$ 4 |

Os documentos aprovados vão para `.fdetools/registros/documentos/`.

### Exemplo no terminal

Na conversa, o Claude cuida destes comandos. Você também pode usá-los direto:

```bash
# 1. Comece, com os logs em anexo
.fdetools/fde squad run incident "Pedidos sumiram na sexta à noite" --attach app.log

# 2. A squad para e indica o que ler. Responda à pergunta do checkpoint
.fdetools/fde squad approve --answer "Confirmei: a consulta trouxe 140 pedidos"

# 3. Siga até a próxima decisão
.fdetools/fde squad continue

# 4. Não gostou do relatório? Devolva com o motivo e continue
.fdetools/fde squad reject --reason "Faltou o impacto financeiro"
.fdetools/fde squad continue
```

`approve` e `reject` só registram a decisão. Quem retoma o trabalho é `continue`.

### Veja os agentes trabalhando

```bash
.fdetools/fde board
```

O board abre uma página no navegador e se atualiza sozinho. Ele mostra:

- quem está trabalhando, quem espera e quem terminou, com tempo e custo;
- na `build`, a tarefa atual e a fase: programando, testando ou revisando;
- quando a squad parou, o motivo e o comando para seguir.

Clique em um passo para ver o resumo e as pendências. O board só mostra: aprovar e devolver continuam na conversa ou no terminal. `Ctrl+C` encerra o board, e as squads continuam.

### Quanto custa

Uma execução de teste de cada squad, em projetos pequenos, em dezembro de 2026:

| Squad | Custo | Tempo dos agentes | Observação |
|---|---|---|---|
| `discovery` | US$ 2,32 | 6 min | Um escopo refeito |
| `incident` | US$ 1,52 | 4 min | |
| `build` | cerca de US$ 2,75 | 8 min | Três tarefas pequenas |
| `delivery` | US$ 1,09 | 3 min | |

Projetos maiores custam mais. Mude o limite de uma execução com `--limit`. Ele é conferido entre chamadas de agentes, então a última pode ultrapassá-lo. Se você interromper a execução ou um agente passar do tempo (10 minutos; 30 para o programador), o gasto dele não entra na conta.

## Delegar código

A squad `build` recebe uma tarefa e devolve uma branch pronta. Diga o que fazer e como saber que ficou pronto:

```bash
.fdetools/fde squad run build "Exportar o relatório em CSV. Pronto quando abrir no Excel com acentos"
```

### O que acontece

1. **Plano.** Os agentes leem o código e propõem as tarefas e os comandos de preparar e testar.
2. **Sua aprovação.** Você confere as tarefas e os comandos exatos.
3. **Construção.** Para cada tarefa, um agente programa com testes, o motor roda os testes, outro agente revisa e o motor faz o commit.
4. **Revisão final.** Um agente confere a mudança inteira contra o pedido.
5. **Entrega.** Você recebe a branch `fde/...` ou devolve com o que falta.

O trabalho acontece em uma cópia separada, a partir do seu último commit. Seus arquivos e a sua branch não são tocados, e **nada é enviado**: push e PR dependem de você. Os commits saem em seu nome, sem assinatura e sem rodar os hooks do repositório.

Se a construção parar, você pode mandar um recado ao programador:

```bash
.fdetools/fde squad continue --guidance "Use a função formatar_data que já existe"
```

### Requisitos

- Repositório git com pelo menos um commit
- Plugin [superpowers](https://github.com/obra/superpowers), cujo método os agentes seguem:

  ```bash
  claude plugin install superpowers@claude-plugins-official
  ```

- No Linux, `bubblewrap` e `socat`

### O que ainda não funciona

- Testes que dependem de rede, Docker ou banco externo
- Submódulos: chegam vazios à cópia de trabalho
- Dependências privadas baixadas por SSH ou com `.netrc`

Maven, Gradle, pnpm e Bundler podem falhar se gravarem fora da pasta do projeto.

## Comandos do dia a dia

Para tarefas menores, use uma skill na conversa do Claude Code:

| Quando | Comando |
|---|---|
| Entrou um projeto | `/fde-start` |
| Começo ou fim do dia | `/fde-day` |
| Antes ou depois de uma reunião | `/fde-meeting` |
| O cliente pediu algo vago ou novo | `/fde-scope` |
| Hora de desenhar como resolver | `/fde-solution` |
| Algo quebrou | `/fde-diagnose` |
| Precisa dar notícias | `/fde-status-update` |
| Vai entregar ou sair de férias | `/fde-handoff` |
| Rodar, acompanhar ou criar squads | `/fde-squad` |

Para acompanhar as squads no navegador, rode `.fdetools/fde board` no terminal.

## Criar uma squad

O caminho mais simples é pedir: "cria uma squad para preparar a reunião semanal". O Claude pergunta o que falta, escreve os arquivos e valida.

Para fazer à mão, crie uma pasta em `.fdetools/squads/`:

```text
.fdetools/squads/reuniao-semanal/
├── squad.json
└── passos/
    ├── levantamento.md
    ├── pauta.md
    └── revisao.md
```

O `squad.json` descreve o fluxo:

```json
{
  "nome": "Reunião semanal",
  "descricao": "Pauta da reunião semanal com o cliente",
  "entrada": "Quando é a reunião e o que preocupa você?",
  "limite_usd": 2,
  "passos": [
    {"id": "levantamento", "agente": "fde-investigador"},
    {"id": "pauta", "agente": "fde-redator", "depende": ["levantamento"]},
    {"id": "revisao", "agente": "fde-revisor", "depende": ["pauta"], "revisa": "pauta"},
    {"id": "aprovar", "checkpoint": "Aprovar a pauta?", "depende": ["revisao"], "publica": {"pauta": "pauta.md"}}
  ]
}
```

Cada passo de agente tem um arquivo com a instrução: o que entregar, em que formato e, no revisor, o que faz reprovar. Checkpoints não precisam de arquivo. No fim, valide:

```bash
.fdetools/fde squad validate reuniao-semanal
```

Todos os campos estão na [skill `fde-squad`](pacote/idiomas/pt-BR/claude/skills/fde-squad/SKILL.md#criar-uma-squad). As atualizações do fdetools não mexem nas squads que você criou.

## Referência

### Instalação

Todos começam com `npx github:Senhordim/fdetools`:

| Comando | O que faz |
|---|---|
| `init` | Instala só para você, fora do git |
| `init --shared` | Instala para versionar com a equipe. Registros e execuções continuam só na sua máquina |
| `init --lang pt-BR` | Instala em português. Com `en`, em inglês |
| `update` | Atualiza. O que você alterou é preservado, e a versão nova fica ao lado, com final `.novo`. Aceita `--lang` para trocar o idioma |
| `remove` | Desinstala. Registros, execuções e squads próprias ficam |

### Nomes até a versão 0.2.0

Os comandos eram em português. No terminal, os antigos continuam valendo, como `squad rodar` e `--anexo`. Ao rodar `update`, as skills e as squads passam a ter os nomes novos: `/fde-dia` vira `/fde-day` e a squad `incidente` vira `incident`. As execuções abertas continuam.

A instalação que já existia continua em português. Para trocar, rode `update --lang en`. Seus registros não são traduzidos, e uma squad que você alterou fica como estava.

### Squads no terminal

Todos começam com `.fdetools/fde squad`:

| Comando | O que faz |
|---|---|
| `list` | Mostra as squads disponíveis |
| `run <squad> "pedido"` | Começa uma execução. Aceita `--attach` e `--limit` |
| `status` | Mostra as etapas, o custo e a próxima decisão |
| `approve` | Aprova o que está em espera. Aceita `--answer` e `--attach` |
| `reject --reason "..."` | Devolve o trabalho para correção |
| `continue` | Segue de onde parou. Aceita `--limit` e `--guidance` |
| `cancel` | Encerra a execução e mantém os arquivos |
| `validate <squad>` | Confere a definição de uma squad |

`run`, `approve`, `reject` e `continue` também aceitam `--mask` ou `--accept-sensitive`, para quando houver [dados sensíveis](#dados-sensíveis).

Com mais de uma execução aberta, informe o id mostrado ao começar: `.fdetools/fde squad status <id>`.

O board é um comando à parte: `.fdetools/fde board`. Aceita `--port N` e `--no-open`, que só mostra o endereço.

### Ações e decisões

```bash
.fdetools/fde summary   # ações por prazo e acessos pendentes
.fdetools/fde action add "Enviar o contrato" --owner Ana --due 2027-01-15
.fdetools/fde action done A-001
.fdetools/fde decision "Usar a API existente" --reason "Evita um serviço novo" --by "Ana"
```

O resumo também cobra os acessos que você ainda espera do cliente. Eles vêm da tabela de sistemas em `.fdetools/registros/projeto.md`, que o `/fde-start` ajuda a preencher:

| Sistema | Para que serve | Dono | Acesso | Desde | Dados pessoais |
|---|---|---|---|---|---|
| API de pedidos | Situação das entregas | Ana | pendente | 2027-01-05 | sim |

`Acesso` pode ser `aprovado`, `pendente`, `negado` ou `a confirmar`.

### Onde fica cada coisa

```text
.fdetools/
├── registros/     contexto, ações, decisões, reuniões e documentos aprovados
├── execucoes/     tudo o que cada squad produziu
├── squads/        squads prontas e as suas
├── arvores/       cópias de trabalho das construções em curso
└── motor/         o programa que executa as squads
.claude/
├── skills/fde-*   comandos da conversa
└── agents/fde-*   papéis dos agentes
```

## Segurança e privacidade

### Seus dados

- O que os agentes leem é enviado ao modelo. **Confirme que o contrato do cliente permite.**
- Registros e execuções ficam só na sua máquina e **sem backup**. O comando `git clean -fdx` apaga tudo.
- O board só responde na sua máquina, em `127.0.0.1`, e não carrega nada da internet.
- Não coloque senhas nem tokens nos pedidos, anexos ou registros.

### Dados sensíveis

Antes de enviar um pedido, uma resposta ou um anexo, o motor procura chaves de serviços conhecidos, chaves privadas, senhas em URL, CPF e cartão. Se achar, para e mostra o tipo e a linha, nunca o valor:

```text
Erro: há dados sensíveis, e nada foi enviado.
  app.log, linha 12: chave da AWS
  app.log, linhas 12, 40 e mais 31: CPF
```

| Para seguir | O que acontece |
|---|---|
| `--mask` | Troca os valores, e também os e-mails, por marcadores como `[CPF-1]`. O mesmo cliente mantém o mesmo marcador naquele comando. O arquivo original não muda |
| `--accept-sensitive` | Envia como está. Na conversa, o Claude precisa da sua confirmação |

Na `build`, uma chave no código novo devolve a tarefa antes do commit. CPF e cartão só geram um aviso no relatório, porque testes costumam usar números fictícios. O relatório também lista os arquivos que não são texto. Se um documento à espera da sua aprovação tiver algum desses dados, a squad avisa.

**O detector reduz enganos, mas não garante que um texto está limpo.** Ele não confere:

- o que você cola direto na conversa, que já foi enviado ao modelo;
- os arquivos do projeto que os agentes leem;
- PDF, planilha, imagem e arquivo compactado, que passam com um aviso;
- nomes, endereços, telefones, senhas soltas ou de servidor local, e CPF ou cartão sem pontuação e sem a palavra "cpf" ou "cartão" por perto.

### O que os agentes podem fazer

| Quem | Permissões |
|---|---|
| Agentes das squads | Só leem arquivos. Não executam comandos nem acessam a internet |
| Programador da `build` | Edita e executa comandos em uma cópia isolada, sem rede e sem as credenciais conhecidas |
| Claude na conversa | Segue as permissões do Claude Code, com uma trava que pede confirmação antes de push, deploy, escrita em banco e envio por MCP |

O isolamento da `build` esconde os arquivos `.env`, as chaves SSH, as credenciais de nuvem e as variáveis de ambiente com cara de segredo. A escrita fica restrita à cópia e a pastas temporárias.

**Leia o comando de preparar antes de aprovar o plano.** Ele instala as dependências e, por isso, usa a rede e pode ler `~/.npmrc` e `~/.pypirc`.

A trava da conversa também impede que o Claude altere as execuções e pede a sua confirmação para aprovar uma etapa. **Ela evita enganos; não é um sandbox.**

## Solução de problemas

| Situação | O que fazer |
|---|---|
| O terminal fechou no meio | `.fdetools/fde squad continue`. O que terminou está salvo |
| A squad parou pelo limite de custo | `.fdetools/fde squad continue --limit 15`, com o novo total |
| "Os testes já falham antes de qualquer mudança" | Eles rodam sem rede e sem credenciais. Se dependem disso, comece de novo e diga no pedido quais testes rodar. Se é defeito, corrija antes ou use `--guidance` para que o conserto seja a primeira tarefa |
| "O isolamento de comandos não funciona aqui" | O sistema recusou o isolamento, o que é comum dentro de contêineres. Rode direto na máquina |
| "Há dados sensíveis, e nada foi enviado" | Repita com `--mask` ou retire os dados. Veja [Dados sensíveis](#dados-sensíveis) |
| A construção não viu uma mudança sua | Ela parte do último commit. Faça o commit e comece de novo |
| Apareceram arquivos `.novo` depois de atualizar | Você tinha alterado os originais. Compare, junte o que quiser e apague os `.novo` |

Não resolveu? [Abra uma issue](https://github.com/Senhordim/fdetools/issues), sem dados do cliente.

## Desenvolvimento

```bash
git clone https://github.com/Senhordim/fdetools.git
cd fdetools
tests/rodar.sh                          # todas as suítes
PYTHON=/usr/bin/python3 tests/rodar.sh  # com outro Python
```

| Pasta | Conteúdo |
|---|---|
| `instalador/` | O que o `npx` executa, em Node |
| `pacote/` | O que é copiado para o projeto |
| `pacote/idiomas/` | Skills, agentes, squads, regras e modelos em cada idioma |
| `pacote/fdetools/motor/` | O motor, em Python e sem dependências |
| `docs/` | Desenhos e planos das partes principais |
| `docs/guia/` | A fonte do guia em PDF. Edite `guia.pt-BR.html` e `guia.en.html` e rode `docs/guia/gerar.sh`, com o Chrome instalado |
| `tests/` | Testes, com um substituto do Claude que não gera custo |

As mensagens são escritas em português no código, e a versão em inglês fica em `pacote/fdetools/motor/en.json` e `instalador/en.json`. Os testes falham se faltar alguma. Issues e pull requests são bem-vindos nos dois idiomas.

## Créditos

Inspirado no [opensquad](https://github.com/renatoasse/opensquad); nenhum código foi copiado. A squad `build` usa o método do [superpowers](https://github.com/obra/superpowers).

## Licença

[MIT](LICENSE)
