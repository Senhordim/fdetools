---
name: fde-escopo
description: Transforma um pedido vago de cliente em problema, métrica de sucesso, limites e primeira entrega. Use em discovery, início de projeto, proposta, PoC ou quando o cliente pedir algo novo.
---

Clientes pedem soluções. Descubra o problema antes de aceitar a solução.

1. Leia `projeto.md`, reuniões e decisões. Não pergunte o que já está lá.
2. Encontre a lacuna que mais mudaria o projeto e pergunte, uma por vez. Se só o cliente souber, escreva a pergunta para a pessoa levar. Terreno a cobrir:
   - Como o trabalho é feito hoje, passo a passo, em um caso real recente?
   - Quanto custa o problema, e de onde vem esse número?
   - Quem usa, quem paga e quem pode barrar?
   - O que já tentaram?
   - Que dados e acessos são necessários, e quem libera?
3. Escreva `.fdetools/registros/documentos/escopo.md`, com no máximo duas páginas:
   - Problema e evidência
   - Resultado: métrica, valor atual, meta, data e como medir
   - Primeira entrega: a menor coisa que um usuário real consegue usar
   - Fora de escopo
   - Dependências do cliente, com dono e data
   - Premissas e como testar cada uma
   - Critério de parada: o que nos faria desistir ou mudar de rumo
4. Passe o `fde-revisor`, corrija e mostre à pessoa.
5. Com o escopo aprovado, atualize `projeto.md` e registre a decisão e as ações.

**Pedido novo no meio do projeto:** compare com o escopo, estime o que ele desloca e ofereça três respostas prontas: entra trocando por algo, fica para depois ou não entra.
