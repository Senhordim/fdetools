---
name: solucao
description: Desenha a solução técnica para o ambiente do cliente, com alternativas, plano de entrega e volta atrás. Use para "como resolver", arquitetura, integração, desenho de PoC ou plano de implementação.
---

1. Leia `projeto.md`, `documentos/escopo.md` e as decisões. Sem métrica de sucesso definida, avise e sugira `/escopo`; siga se a pessoa quiser.
2. Se houver código do cliente, use o `investigador` para levantar como o fluxo funciona hoje e quais convenções seguir.
3. Apresente duas ou três alternativas reais, incluindo a mais simples, que pode ser configuração ou processo, sem código. Compare tempo até o primeiro uso, risco, operação depois da saída do FDE e reversibilidade. Recomende uma e espere a escolha.
4. Escreva `documentos/solucao.md`:
   - Decisão e motivo
   - Fluxo atual e novo (diagrama em texto, se ajudar)
   - Dados e acessos: o que entra, o que sai, onde fica
   - Falhas esperadas e o que acontece em cada uma
   - Entregas em fatias, cada uma demonstrável, com a premissa mais arriscada primeiro
   - Como validar com a métrica do escopo
   - Como voltar atrás
   - Quem opera depois
5. Passe o `cetico`. Corrija o que proceder e mostre à pessoa o que ficou em aberto.
6. Registre a decisão e as ações.

Para implementar, trabalhe no repositório do cliente, em branch própria, seguindo as convenções dele, com testes.
