# Comandos em inglês e textos em dois idiomas

Aprovado em 2 de janeiro de 2027. Sai na versão 0.3.0.

## Por quê

O fdetools é de código aberto e quer servir a pessoas de qualquer país. Os comandos eram em português, e quem lê um README em inglês travaria no primeiro deles.

## O que muda

**Um nome só, em inglês, para tudo o que se digita.** Os nomes antigos continuam valendo no terminal, sem aparecer na ajuda.

| Antes | Agora |
|---|---|
| `init --compartilhar`, `remover` | `init --shared`, `remove` |
| `resumo`, `sessao`, `decisao` | `summary`, `session`, `decision` |
| `acao add`, `acao feita`, `acao lista` | `action add`, `action done`, `action list` |
| `--dono`, `--prazo`, `--quem`, `--origem`, `--hoje` | `--owner`, `--due`, `--by`, `--source`, `--today` |
| `board --porta --sem-abrir` | `board --port --no-open` |
| `squad lista`, `rodar`, `validar` | `squad list`, `run`, `validate` |
| `squad aprovar`, `rejeitar`, `continuar`, `cancelar` | `squad approve`, `reject`, `continue`, `cancel` |
| `--anexo`, `--limite`, `--resposta`, `--motivo` | `--attach`, `--limit`, `--answer`, `--reason` |
| `--orientacao`, `--passo` | `--guidance`, `--step` |
| `--mascarar`, `--aceitar-sensiveis` | `--mask`, `--accept-sensitive` |
| squads `incidente`, `construcao`, `entrega` | `incident`, `build`, `delivery` |
| `/fde-inicio`, `/fde-dia`, `/fde-reuniao` | `/fde-start`, `/fde-day`, `/fde-meeting` |
| `/fde-escopo`, `/fde-solucao`, `/fde-diagnostico` | `/fde-scope`, `/fde-solution`, `/fde-diagnose` |
| `/fde-atualizacao` | `/fde-status-update` |

**Textos em pt-BR e em inglês:** mensagens, ajuda, board, skills, agentes, squads, modelos, README e guia.

**Escolha do idioma.** `init --lang en|pt-BR`. Sem a opção, português se o sistema estiver em português; senão, inglês. Fica no `manifesto.json`. `update --lang` troca. Instalação sem idioma gravado é em português.

## Como

- `pacote/fdetools/` tem o que é comum (motor). `pacote/idiomas/<idioma>/` tem skills, agentes, squads, regras e modelos. A instalação junta o comum com um dos idiomas.
- O texto original das mensagens é o português, no próprio código, dentro de `t("...")`. `motor/en.json` traz a versão em inglês, com o português como chave. Não há texto sem tradução: um teste compara o código com o catálogo.
- O instalador faz o mesmo, com `instalador/en.json`.
- Os nomes antigos são trocados pelos novos antes de o comando ser lido. A trava da conversa reconhece os dois.

## Cuidados

- **Trava de segurança:** `approve`, `reject` e `--accept-sensitive` pedem confirmação, como os nomes antigos.
- **Execuções abertas** continuam depois do `update`: a definição e as instruções foram copiadas para a execução, e os agentes não mudam de nome.
- **Squad do pacote alterada pela pessoa:** a pasta com o nome antigo fica inteira, e não pela metade.
- **Tabela de acessos e registros:** as colunas e situações valem nos dois idiomas, qualquer que seja o do projeto.

## Fica em português

Código, desenhos e planos em `docs/`, nomes de pastas e arquivos internos, campos do `squad.json` e nomes dos agentes. Mudar esses nomes quebraria projetos e squads que já existem. O README em inglês explica cada um.

## O que mudou ao programar

- A função de tradução do motor se chama `tr()`, e `en.json` tem duas partes: `motor` e `board`. O servidor do board põe na página só as traduções dela.
- Se `en.json` faltar ou estiver quebrado, as mensagens saem em português em vez de dar erro. Um erro ali desligaria a trava da conversa.
- O resumo do mascaramento conta por tipo (`CPF (2)`) em vez de montar a frase "2 de CPF", que não se traduz bem.
- As fontes do guia são `guia.pt-BR.html` e `guia.en.html`. O PDF em português manteve o endereço, `docs/guia-fdetools.pdf`; o inglês é `docs/fdetools-guide.pdf`.
