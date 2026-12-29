# fdetools

Squads de agentes para o dia a dia de um Forward Deployed Engineer, dentro do Claude Code.

Uma squad é uma equipe de agentes que trabalha em etapas. O motor decide a ordem, roda em paralelo o que dá, manda refazer o que o revisor reprova e **para nas decisões que são suas**. Você pode fechar o terminal e continuar depois.

## Instalar

Requer Claude Code, Node 20+ e Python 3.9+, em macOS ou Linux. Dentro do projeto, com código ou vazio:

```bash
npx github:Senhordim/fdetools init
claude
```

Na primeira vez, aceite a confiança na pasta, pois as travas dependem disso. Depois, comece com `/fde-inicio`.

A instalação é **invisível para o git do projeto**: nada aparece em `git status`. Para versionar com a equipe, use `init --compartilhar`. Nesse modo, vão para o repositório as skills, as squads e o motor; registros e execuções continuam só na sua máquina.

| Comando | O que faz |
|---|---|
| `npx github:Senhordim/fdetools update` | Atualiza. O que você alterou é preservado, e a versão nova fica ao lado, com final `.novo` |
| `npx github:Senhordim/fdetools remover` | Desinstala. Seus registros, execuções e squads próprias ficam |

## Squads

Peça na conversa ("roda a discovery para este pedido") ou use `/fde-squad`.

| Squad | Do que parte | O que entrega | Suas decisões | Limite |
|---|---|---|---|---|
| `discovery` | Pedido vago do cliente | Escopo e solução | Responder às lacunas, aprovar o escopo, escolher a alternativa, aprovar a solução | US$ 5 |
| `incidente` | Sintoma e logs | Causa, relatório e mensagem ao cliente | Verificar a causa, aprovar o relatório | US$ 4 |
| `construcao` | Tarefa delegada | Branch testada e revisada | Aprovar o plano, receber a branch | US$ 10 |
| `entrega` | Projeto pronto | Handoff para quem vai operar | Aprovar o handoff | US$ 4 |

Custo e tempo de agentes em uma execução de teste de cada, em projetos pequenos (dezembro de 2026): `discovery` US$ 2,32 e 6 min, com um escopo refeito; `incidente` US$ 1,52 e 4 min; `construcao` cerca de US$ 2,75 e 8 min, com três tarefas pequenas; `entrega` US$ 1,09 e 3 min. Projetos maiores custam mais.

Você também pode usar o motor direto no terminal:

```bash
.fdetools/fde squad rodar incidente "Pedidos sumiram na sexta à noite" --anexo app.log
.fdetools/fde squad status
.fdetools/fde squad aprovar --resposta "Confirmei: a consulta trouxe 140 pedidos"
.fdetools/fde squad rejeitar --motivo "Faltou o impacto financeiro"
.fdetools/fde squad continuar
```

### Delegar código

```bash
.fdetools/fde squad rodar construcao "Exportar o relatório em CSV. Pronto quando abrir no Excel com acentos"
```

Você aprova o plano e recebe uma branch `fde/...`. No meio, para cada tarefa, um agente programa com testes, o motor roda os testes, outro agente revisa e o motor faz o commit. Seus arquivos e a sua branch não são tocados, e **nada é enviado**: push e PR dependem de você.

- Requer git com ao menos um commit e o plugin [superpowers](https://github.com/obra/superpowers), cujo método os agentes seguem: `claude plugin install superpowers@claude-plugins-official`. No Linux, também `bubblewrap` e `socat`.
- O programador e os testes rodam isolados: sem rede, sem os `.env` do projeto nem as credenciais conhecidas (chaves SSH, nuvem, variáveis com cara de segredo), e com escrita só na cópia de trabalho e em pastas temporárias. A exceção é o comando de preparar, que você aprova: ele usa a rede e lê `~/.npmrc` e `~/.pypirc`, por causa de pacotes privados.
- Testes que dependem de rede, Docker ou banco externo não funcionam ali.
- Travou? `continuar --orientacao "use a função x"` manda um recado ao programador.

### Criar a sua

Peça: "cria uma squad para preparar a reunião semanal". O `/fde-squad` conversa com você, escreve os arquivos em `.fdetools/squads/<nome>/` e valida. Atualizações não mexem nas suas squads.

## Outros comandos

Para tarefas menores, sem squad:

| Quando | Comando |
|---|---|
| Entrou um projeto | `/fde-inicio` |
| Começo e fim do dia | `/fde-dia` |
| Antes ou depois de uma reunião | `/fde-reuniao` |
| O cliente pediu algo vago ou novo | `/fde-escopo` |
| Hora de desenhar como resolver | `/fde-solucao` |
| Algo quebrou | `/fde-diagnostico` |
| Precisa dar notícias | `/fde-atualizacao` |
| Vai entregar ou sair de férias | `/fde-handoff` |

## Dados, segurança e limites

- Registros e execuções ficam em `.fdetools/`, só na sua máquina e **sem backup**. `git clean -fdx` apaga tudo.
- O que os agentes leem é enviado ao modelo. Confirme que o contrato do cliente permite.
- Os agentes das squads **só leem arquivos**: não executam comandos, não testam procedimentos e não acessam a internet. A exceção é o programador da `construcao`, que trabalha isolado.
- Na conversa, um hook pede confirmação antes de push, deploy, escrita em banco e envio por MCP. Ele também pede a sua confirmação para aprovar uma etapa e impede que o Claude altere execuções. **O hook evita enganos; não é um sandbox.**
- O limite de custo é conferido entre passos, então o último pode ultrapassá-lo um pouco. Se você interromper (Ctrl+C, terminal fechado) ou um agente passar do tempo limite (10 minutos; 30 para o programador), o gasto do agente em curso não entra na conta.

## Desenvolver

```bash
tests/rodar.sh                         # todas as suítes
PYTHON=/usr/bin/python3 tests/rodar.sh # com outro Python
```

`instalador/` é o que o `npx` executa; `pacote/` é o que vai para o projeto. O motor fica em `pacote/fdetools/motor/`, em Python e sem dependências.

Inspirado no [opensquad](https://github.com/renatoasse/opensquad); nenhum código foi copiado.

## Licença

[MIT](LICENSE)
