---
name: dia
description: Monta o plano do dia do FDE a partir de ações, prazos e riscos do cliente ativo, e fecha o dia registrando o que mudou. Use para "o que tenho hoje", "bom dia", "por onde começo" ou "fechar o dia".
---

## Começar o dia

1. Rode `./fde lista` e `./fde resumo`. Leia `projeto.md` e a reunião mais recente.
2. Se houver agenda, tickets ou mensagens conectados por MCP, consulte só o que for deste cliente. Se não houver, siga sem isso e diga que não consultou.
3. Responda em uma tela:
   - **Faça primeiro:** uma única coisa, com o motivo. Prefira o que destrava outras pessoas ou vence antes.
   - **Depois:** até três itens.
   - **Cobrar:** o que depende de outras pessoas, com uma mensagem pronta para copiar.
   - **Atenção:** risco, atraso ou marco próximo. Omita se não houver.
4. Se outro cliente tiver atrasos na contagem de `./fde lista`, avise em uma linha.

Se tudo estiver atrasado, não liste tudo como urgente: proponha o que renegociar.

## Fechar o dia

1. Pergunte o que andou, em uma pergunta só. Se o trabalho foi nesta conversa, proponha você a lista.
2. Atualize ações e decisões pelo CLI, e riscos e marcos em `projeto.md`.
3. Mostre o que mudou e qual é o primeiro passo de amanhã.
