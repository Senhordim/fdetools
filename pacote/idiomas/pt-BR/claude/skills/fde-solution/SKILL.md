---
name: fde-solution
description: Desenha a solução técnica para o ambiente do cliente, com alternativas, plano de entrega e volta atrás. Use para "como resolver", arquitetura, integração, desenho de PoC ou plano de implementação.
---

1. Leia `projeto.md`, `.fdetools/registros/documentos/escopo.md` (ou `scope.md`, se o projeto já foi em inglês) e as decisões. Sem métrica de sucesso definida, avise e sugira `/fde-scope`; siga se a pessoa quiser.
2. Se houver código do cliente, use o `fde-investigador` para levantar como o fluxo funciona hoje e quais convenções seguir.
3. Apresente duas ou três alternativas reais, incluindo a mais simples, que pode ser configuração ou processo, sem código. Compare tempo até o primeiro uso, risco, operação depois da saída do FDE e reversibilidade. Recomende uma e espere a escolha.
4. Escreva `.fdetools/registros/documentos/solucao.md`:
   - Decisão e motivo
   - Fluxo atual e novo (diagrama em texto, se ajudar)
   - Dados e acessos: o que entra, o que sai, onde fica
   - Falhas esperadas e o que acontece em cada uma
   - Entregas em fatias, cada uma demonstrável, com a premissa mais arriscada primeiro
   - Como validar com a métrica do escopo
   - Como voltar atrás
   - Quem opera depois
5. Passe o `fde-cetico`. Corrija o que proceder e mostre à pessoa o que ficou em aberto.
6. Registre a decisão e as ações.

Para implementar, ofereça delegar à squad `build` (`/fde-squad`): ela programa, testa e revisa em uma cópia isolada e entrega uma branch. Se a pessoa preferir fazer na conversa, use branch própria e siga as convenções do repositório, com testes.
