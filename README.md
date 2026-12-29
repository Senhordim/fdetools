# fdetools

Uma squad de agentes para o dia a dia de um Forward Deployed Engineer, no Claude Code.

## Começar

Requer Claude Code e Python 3.9+. Não há dependências para instalar.

```bash
cd fdetools
claude
```

Na primeira vez, aceite a confiança na pasta, pois as travas dependem disso. Depois:

```
/cliente novo: Acme, automação do contas a pagar
```

## Comandos

| Quando | Comando |
|---|---|
| Entrou um projeto, ou vai trocar de cliente | `/cliente` |
| Começo e fim do dia | `/dia` |
| Antes ou depois de uma reunião | `/reuniao` |
| O cliente pediu algo vago ou novo | `/escopo` |
| Hora de desenhar como resolver | `/solucao` |
| Algo quebrou | `/diagnostico` |
| Precisa dar notícias | `/atualizacao` |
| Vai entregar ou sair de férias | `/handoff` |

Também funciona pedir em linguagem natural. Nos bastidores há três agentes: `investigador` (lê código e logs), `cetico` (tenta derrubar a solução) e `revisor` (confere o que vai ao cliente).

## Trabalhar no código do cliente

```bash
FDE_CLIENTE=acme claude --add-dir ~/caminho/do/repo-do-cliente
```

`FDE_CLIENTE` fixa o cliente daquele terminal. Use sempre que tiver dois clientes abertos.

## Dados e segurança

- `clientes/` está no `.gitignore`: os dados ficam só na sua máquina e **não têm backup**. Se quiser versionar, crie um repositório privado separado por cliente dentro de `clientes/<slug>/`, conforme o contrato.
- O que o Claude lê é enviado ao modelo. Confirme que o contrato do cliente permite.
- Um hook bloqueia o acesso a outros clientes e pede confirmação antes de push, deploy, escrita em banco e envio por MCP.
- **O hook evita enganos; não é um sandbox.** Uma busca na raiz do projeto, um script ou um comando incomum podem passar. Se o contrato exigir isolamento, use uma cópia do fdetools por cliente.

## Desenvolver

```bash
python3 -m unittest discover -s tests
```

A lógica exata fica em `tools/fde.py`, as travas em `tools/guarda.py` e o comportamento em `.claude/skills/` e `.claude/agents/`.

Inspirado no [opensquad](https://github.com/renatoasse/opensquad); nenhum código foi copiado.

## Licença

[MIT](LICENSE)
