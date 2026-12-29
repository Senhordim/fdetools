# Squad `construcao`: delegar uma tarefa de ponta a ponta

Situação: aprovada em 2026-12-28.

## Intenção

O FDE delega uma tarefa de código e recebe uma branch pronta, testada e revisada, sem conduzir cada passo. As squads atuais param no documento; esta continua até o código.

**Fracassa se** alterar os arquivos da pessoa ou a `main`, publicar algo sem ordem, disser que funciona sem ter testado, ou exigir acompanhamento a cada tarefa.

## O que a pessoa vê

```
rodar construcao "o que precisa ser feito"
  contexto        lê o código, acha os comandos de preparar e testar
  plano           tarefas pequenas, cada uma com critério de pronto
▣ aprovar-plano   a pessoa aprova o plano, os comandos e o limite de custo
  para cada tarefa, em ordem:
    programar     TDD, na área isolada
    testar        o motor roda os testes; falhou, volta para programar
    revisar       fde-revisor lê o diff; reprovou, volta para programar
    gravar        o motor faz o commit
  revisao-final   fde-cetico lê a branch inteira contra o pedido
▣ receber         branch pronta e relatório: o que mudou, como testar, o que ficou de fora
```

São duas decisões da pessoa. Duas correções sem sucesso na mesma tarefa pausam a execução.

## Abordagens consideradas

1. **O motor conduz cada tarefa (escolhida).** Retoma do meio, mostra custo por tarefa e confere cada uma. Custo: o motor aprende a repetir passos sobre uma lista.
2. **Uma sessão longa conduz tudo com o superpowers.** Mais rápida de fazer. Se cair, a retomada é frágil, e a conferência fica para o fim.
3. **Só orientar a conversa a usar o superpowers.** Não é delegar: a pessoa continua conduzindo.

## Fatos verificados (Claude Code 2.1.358, macOS, repositório fictício)

- Um agente em `claude -p`, dentro de um worktree e com o sandbox ligado por `--settings`, escreveu o teste, viu falhar, corrigiu e viu passar, por US$ 0,23.
- `--plugin-dir` carrega o superpowers mesmo com `--setting-sources project,local`.
- Barrados: rede (`curl`), leitura do `.env` original por Bash, escrita na home e em `.git/hooks`, e a ferramenta Write fora do worktree.
- **Não barrado:** escrita por Bash em `/private/tmp/claude-501`, fora do worktree. Causa provável, não confirmada: o sandbox libera a área temporária.
- `/tmp/claude-<uid>` é a área temporária fixa do sandbox. Dá para bloqueá-la, mas todo comando do agente passa a devolver um erro falso. Fica liberada.
- `sandbox-exec` isola os comandos do motor no macOS: testes, node e `localhost` funcionam; rede (inclusive por IP direto, depois de um ajuste), Docker, `.env`, `.git/hooks` e escrita fora da área são barrados.
- O commit pelo agente funciona e inclui lixo como `__pycache__` se o `.gitignore` não o cobrir.

## Desenho

**Área isolada.** Um worktree em `.fdetools/arvores/<execução>`, na branch `fde/<execução>`, criada a partir do commit atual. Mudanças não commitadas da pessoa não entram; o motor avisa. No fim, o worktree sai e a branch fica. Cancelar também preserva a branch.

**Agente `fde-programador`.** O único que escreve e executa comandos. Roda com sandbox obrigatório (se não estiver disponível, o motor recusa), sem rede, sem MCP, sem ler `.env`, chaves e credenciais. Não faz commit nem push. Tempo limite de 30 minutos. Os demais continuam só lendo.

**Quem confere é o motor.** Os comandos `preparar` e `testar` são achados em `contexto` e aprovados pela pessoa com o plano. O motor os executa e lê o código de saída; o "passou" do agente não conta. Antes da primeira tarefa, roda os testes como estão: se já falham, pausa e pergunta.

**Testes rodam isolados.** Eles executam código que um agente escreveu, então o motor também precisa rodá-los em sandbox. `preparar` é a exceção: baixa dependências, portanto usa a rede, e roda só uma vez, antes de qualquer código de agente.

**Commits.** Um por tarefa, feito pelo motor depois de testes e revisão, com a identidade git da pessoa e com os hooks do repositório desligados. Arquivos não previstos no plano aparecem no relatório.

**Superpowers como método.** O plano segue `writing-plans`; o programador, `test-driven-development`; uma tarefa devolvida, `systematic-debugging`. O motor usa a cópia já instalada na máquina. Se não houver, `rodar` recusa e mostra o comando de instalação. Os planos ficam em `.fdetools/`, nunca em `docs/superpowers/` do cliente.

**Formato.** Duas novidades em `squad.json`: um passo pode produzir uma lista de `tarefas`, e um bloco `para_cada` repete passos sobre ela. Isso serve também para squads próprias. As tarefas rodam uma por vez.

**Depois.** Na conversa, `/fde-squad` mostra o relatório e oferece push e PR. Eles só acontecem com o ok da pessoa e passam pela trava atual.

## Fora de escopo

Push, PR, merge e deploy automáticos; tarefas em paralelo; mais de um repositório; projeto sem git ou sem nenhum commit; testes que dependem de rede ou de banco externo (o motor pausa e explica).

## Riscos

| Risco | Tratamento |
|---|---|
| O sandbox não cobre os testes que o motor executa | Primeira tarefa do plano: provar isso no macOS e no Linux. Se não der, a squad só roda onde der |
| Área temporária gravável pelo agente | Confirmar a causa e restringir; se não for possível, documentar |
| Custo alto | Medir em um caso real antes de fixar o limite; conferência de custo entre tarefas |
| Projeto sem testes | A primeira tarefa do plano cria o mínimo; a pessoa vê isso ao aprovar |
| Código correto, mas fora do pedido | Revisão por tarefa contra o critério de pronto e revisão final contra o pedido |

## Como saberemos que funciona

Em um repositório fictício com testes, a squad entrega uma função nova em duas ou três tarefas; a `main` e os arquivos da pessoa ficam idênticos; um `kill -9` no meio não refaz tarefas prontas; um teste quebrado de propósito nunca vira commit; e uma tentativa de escrever fora da área ou de fazer push é barrada.

## Fica a cargo de quem constrói

Nomes internos, texto das instruções, formato do relatório e organização dos módulos.
