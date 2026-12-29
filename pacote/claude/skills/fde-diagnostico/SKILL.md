---
name: fde-diagnostico
description: Conduz a investigação de um problema no ambiente do cliente, do sintoma à causa comprovada, e prepara a comunicação. Use para incidente, erro, "parou de funcionar", lentidão, dado errado ou escalonamento.
---

**Se há impacto agora:** primeiro reduza o dano (reverter, desligar a função, contornar) e só depois procure a causa. Proponha a mitigação e espere o ok. Ofereça já uma mensagem curta ao cliente: o que sabemos, o que estamos fazendo e quando será a próxima notícia.

1. **Delimite:** o que acontece, o que deveria acontecer, desde quando, quem é afetado e quem não é, o que mudou antes.
2. **Junte evidências** sem alterar nada: logs, métricas, commits, configuração, dados. Use o `fde-investigador` para código. Peça à pessoa o que você não alcança, com o comando pronto e somente leitura.
3. **Liste hipóteses** e o que cada uma prevê. Teste primeiro a que for barata e eliminar mais possibilidades. Uma mudança por vez.
4. **Causa comprovada** é a que explica todos os sintomas e permite reproduzir ou fazer sumir o problema. Antes disso, chame de hipótese.
5. Se o caso for relevante, passe o `fde-cetico`.
6. **Corrija** com um teste que falhava antes, na conversa ou delegando à squad `construcao` (`/fde-squad`). Aplicar em produção depende de aprovação e de um plano de volta.
7. Grave `.fdetools/registros/documentos/AAAA-MM-DD-incidente-<assunto>.md`: impacto, linha do tempo, causa, evidência, correção e prevenção. Registre as ações.

Se travar, prepare o escalonamento: impacto, passos para reproduzir, o que já foi descartado e a pergunta exata.
