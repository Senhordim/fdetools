---
name: fde-squad
description: Roda, acompanha e cria squads, que são equipes de agentes que trabalham em etapas e param nas decisões da pessoa. Use quando pedirem para rodar uma squad (discovery, incidente, construcao, entrega ou outra), delegar uma tarefa de código de ponta a ponta, continuar ou aprovar uma execução, saber como ela está, ver os agentes trabalhando (board), ou criar uma squad nova.
---

O motor (`.fdetools/fde squad`) decide a ordem, chama os agentes e guarda tudo em `.fdetools/execucoes/`. Você faz a ponte com a pessoa. Não faça o trabalho dos agentes nem edite `.fdetools/execucoes/`.

Comece por `.fdetools/fde squad lista` e `.fdetools/fde squad status`. Se houver execução aberta, diga em que ponto está antes de começar outra.

## Rodar

1. Escolha a squad com a pessoa. Tarefa pequena não precisa de squad: indique a skill (`/fde-escopo`, `/fde-diagnostico`, `/fde-handoff`).
2. Junte a entrada: o pedido nas palavras da pessoa e o que ela já sabe. Logs e outros arquivos vão com `--anexo`. Não coloque segredos.

   Se o comando recusar por **dados sensíveis**, nada foi enviado. Diga o que ele achou e sugira `--mascarar`, que troca os valores por marcadores como `[CPF-1]` e não muda o arquivo original. Só use `--aceitar-sensiveis` se a pessoa pedir, sabendo que o valor irá para o modelo. Vale também para `aprovar`, `rejeitar` e `continuar`.
3. Diga o limite de custo da squad e rode com o ok: o comando abaixo. Leva minutos, então rode em segundo plano e avise quando parar.

   ```bash
   .fdetools/fde squad rodar <squad> - --anexo arquivo <<'FIM'
   o pedido, com quantas linhas precisar
   FIM
   ```

   O `-` com `<<'FIM'` passa o texto intacto. Entre aspas, o shell interpretaria `$` e crases de um texto colado.

4. Ofereça o board, que mostra os agentes trabalhando no navegador: `.fdetools/fde board`, também em segundo plano. Passe o endereço que ele imprimir. Um board serve para todas as execuções do projeto: não abra outro. Ele só mostra; as decisões continuam aqui.

## Quando parar para uma decisão

1. Leia os documentos que a saída indica.
2. Apresente em poucas linhas: a decisão, o que os documentos dizem, os pontos fracos que o revisor achou e o caminho dos arquivos. Se forem perguntas, faça-as na conversa.
3. **Espere a resposta. Aprovar e rejeitar são decisões da pessoa:** nunca decida por ela, nem quando o resultado parecer óbvio.
4. Registre com as palavras dela: `aprovar --resposta -` ou `rejeitar --motivo -`, também com `<<'FIM'`. Depois, `continuar`, também em segundo plano. Os dois primeiros pedem confirmação; é esperado.

Falha ou limite de custo: explique o que houve e pergunte antes de continuar ou de aumentar o limite.

Se a saída disser **atenção** em um documento, conte à pessoa antes de ela aprovar: há um dado sensível nele.

## Delegar código: `construcao`

Junte o pedido e como a pessoa saberá que ficou pronto. Se houver escopo ou solução aprovados, diga na entrada. A squad parte do último commit: avise se houver mudanças não commitadas que importam. Os commits saem sem assinatura e sem rodar os hooks do repositório.

- **Aprovar o plano:** mostre as tarefas e os comandos exatos que o motor vai rodar. É a única parada antes de o código ficar pronto.
- **Parou por falha:** explique a causa e proponha um recado. Com o ok, use `continuar --orientacao -`, com `<<'FIM'`.
- **Parou por dados sensíveis:** o código novo parece ter uma chave ou senha. Mostre o arquivo e a linha. Se for falso alarme, `continuar --aceitar-sensiveis` libera só o que foi apontado; a decisão é da pessoa.
- **Receber:** resuma o que mudou, o que o revisor apontou e o que testar à mão. Se faltar algo, `rejeitar --motivo -` cria uma tarefa de correção.
- **Depois de receber:** a branch `fde/...` fica no repositório. Ofereça push e PR. Só faça com o ok, e escreva o PR sem citar o fdetools nem os registros.

## Depois de uma aprovação

Proponha o que registrar: decisões (`.fdetools/fde decisao`), ações (`.fdetools/fde acao add`) e mudanças em `projeto.md`. Grave com o ok. Os documentos aprovados já estão em `.fdetools/registros/documentos/`.

## Criar uma squad

1. Pergunte o que ainda não souber, uma coisa por vez: qual trabalho se repete, que documento sai no fim, em que pontos a pessoa quer decidir.
2. Leia `.fdetools/squads/discovery/` como exemplo, ou `construcao/` se ela for escrever código. Desenhe o menor fluxo que resolve, de três a seis passos, com um revisor antes de cada decisão importante. Mostre os passos e espere o ok.
3. Escreva `.fdetools/squads/<nome>/squad.json` e um `passos/<id>.md` para cada passo de agente. O nome usa só letras minúsculas, números e hífen.
4. Termine só quando `.fdetools/fde squad validar <nome>` passar.

Campos da squad: `nome`, `descricao`, `entrada` (pergunta feita a quem roda), `limite_usd`, `passos` e `codigo` (`"obrigatorio"` se não fizer sentido sem código).

| Campo do passo | Uso |
|---|---|
| `id` | Nome do passo |
| `agente` | Quem faz: um arquivo de `.claude/agents/`, sem o `.md` |
| `checkpoint` | No lugar de `agente`: a pergunta para a pessoa |
| `depende` | Passos que precisam terminar antes. Sem dependência entre si, rodam em paralelo |
| `revisa` | O passo que este agente julga. Se reprovar, o motor manda refazer |
| `requer_codigo` | Pula o passo se o projeto não tiver código |
| `aceita_resposta` | No checkpoint: a resposta da pessoa segue para os próximos passos |
| `produz` | `"tarefas"`: o agente entrega uma lista de tarefas e os comandos de preparar e testar |
| `para_cada` | O passo que produziu as tarefas. O agente, `fde-programador`, faz uma por vez em cópia isolada, e o motor testa e grava. No máximo um por squad. Exige `revisor`, um checkpoint depois do plano e `codigo: "obrigatorio"` |
| `revisor` | Junto de `para_cada`: o agente que revisa cada tarefa |
| `publica` | No checkpoint: `{"passo": "arquivo.md"}` copia o documento aprovado para os registros |

A instrução de cada passo diz o que entregar, as seções, o tamanho máximo e, no revisor, o que faz reprovar. Fora o `fde-programador`, os agentes só leem arquivos: não executam comandos, não acessam a internet e não veem a conversa. Reaproveite os agentes `fde-*`; crie outro, com `tools: Read, Grep, Glob` e sem o prefixo `fde-`, só se nenhum servir.
