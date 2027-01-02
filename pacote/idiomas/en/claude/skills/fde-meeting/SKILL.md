---
name: fde-reuniao
description: Prepara uma reunião com o cliente ou transforma transcrição e notas em decisões, ações com dono e prazo, e riscos. Use para "preparar reunião", "acabei de sair da reunião" ou quando colarem uma transcrição.
---

## Antes

Leia `projeto.md`, `decisoes.md`, `.fdetools/fde resumo` e a última nota. Entregue meia página: o que precisa sair decidido, as perguntas em ordem de importância, o que devemos ao cliente e o assunto delicado, se houver.

## Depois

1. Use o texto colado, o arquivo indicado ou a transcrição de um MCP conectado.
2. Extraia, sem gravar ainda:
   - **Decisões:** só o que foi de fato decidido, com quem decidiu e o motivo. "Seria bom" e "vamos ver" não são decisões.
   - **Ações:** verbo, dono e prazo. Sem dono ou prazo dito, marque "a confirmar" e não deduza. Converta "sexta" em data a partir do dia da reunião.
   - **Riscos e mudanças de escopo:** principalmente pedidos novos ditos de passagem.
   - **Acessos:** pedidos, liberados ou negados, para a tabela de sistemas de `projeto.md`.
   - **Contradições** com `decisoes.md` ou `projeto.md`.
3. Mostre a lista e peça correções. A transcrição erra nomes e números; destaque os que parecerem suspeitos.
4. Depois do ok, grave a nota em `.fdetools/registros/reunioes/AAAA-MM-DD-assunto.md`, registre ações e decisões pelo CLI com `--origem` apontando para a nota e atualize `projeto.md`. Prazo a confirmar fica sem `--prazo`.
5. Ofereça a mensagem de recapitulação para o cliente: decisões, quem faz o quê até quando, e pontos em aberto. Só o rascunho.
