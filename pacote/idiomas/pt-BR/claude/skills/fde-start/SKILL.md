---
name: fde-inicio
description: Prepara o contexto do projeto logo depois de instalar o fdetools, em repositório existente ou pasta vazia. Use para "começar o projeto", "configurar o fdetools", "conhecer este código" ou quando projeto.md ainda estiver todo "a confirmar".
---

Preencha `.fdetools/registros/projeto.md` com o que se sabe e mostre o que falta.

**Se já houver código:**
1. Use o `fde-investigador` para responder: o que o sistema faz e para quem, como se executa e publica, que integrações tem e onde estão os riscos visíveis. Peça evidências.
2. Mostre em poucas linhas o que ele achou e peça que a pessoa conte o que o código não mostra: o problema, o cliente, as pessoas, os prazos. Aceite e-mail, proposta ou notas colados.

**Se a pasta estiver vazia:**
1. Peça que a pessoa conte a ideia ou o pedido do cliente do jeito dela. Não aplique um questionário.
2. Não crie código agora.

**Nos dois casos:**
1. Proponha o conteúdo de `projeto.md`. Separe o que foi dito, o que veio do código (com o arquivo) e o que é inferência. O resto fica "a confirmar".
2. Preencha a tabela de sistemas em Ambiente: as integrações vistas no código entram com o acesso "a confirmar", e a pessoa diz o que já pediu, a quem e quando. Nunca anote a credencial, só onde ela está guardada. Se um `projeto.md` antigo não tiver a tabela, ofereça incluí-la com as colunas de `.fdetools/modelos/registros/projeto.md`.
3. Grave depois do ok.
4. Termine com as três lacunas que mais podem comprometer o projeto e a quem perguntar cada uma. Se o problema ainda estiver vago, sugira a squad `discovery` com `/fde-squad` ou, para algo rápido, `/fde-escopo`.
