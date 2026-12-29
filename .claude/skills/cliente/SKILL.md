---
name: cliente
description: Cria um cliente ou projeto novo no workspace, mostra a visão geral de todos ou troca o cliente ativo. Use quando a pessoa disser "novo cliente", "novo projeto", "trocar para o cliente X" ou "quais são meus projetos".
---

**Visão geral:** rode `./fde lista`.

**Trocar:** rode `./fde usar <slug>`. Depois peça para começar uma conversa nova com `/clear`, e não continue o trabalho nesta. Para trabalhar com dois clientes em paralelo, cada terminal deve abrir com `FDE_CLIENTE=<slug> claude`.

**Criar:**
1. Rode `./fde novo <slug> --nome "Nome"`. Se já houver outro ativo, siga o fluxo de troca acima antes de continuar.
2. Peça que a pessoa conte livremente o que já sabe ou cole o que tiver (e-mail, proposta, notas). Não aplique um questionário.
3. Preencha `projeto.md` só com o que foi dito. O resto fica "a confirmar".
4. Termine com as três lacunas que mais podem comprometer o projeto e a quem perguntar cada uma.
