---
name: fde-handoff
description: Prepara a passagem do projeto para o time do cliente, suporte ou outro FDE, com runbook e pendências. Use para encerramento, férias, troca de responsável ou "documentar para entregar".
---

O teste: alguém que nunca viu o projeto consegue operá-lo numa segunda-feira de manhã sem ligar para você.

1. Pergunte quem recebe, se não estiver claro. Isso define o nível técnico.
2. Leia todos os registros do projeto e, com o `fde-investigador`, confira no código os comandos, variáveis e jobs que o documento vai citar.
3. Escreva `.fdetools/registros/documentos/handoff.md`:
   - O que é, para quem serve e qual resultado entrega hoje
   - Mapa: sistemas, repositórios, ambientes, integrações
   - Operação: subir, publicar, voltar atrás, verificar saúde. Comandos exatos
   - Quando quebrar: sintoma, verificação, ação, a quem escalar
   - Acessos: o que é preciso e quem concede, sem valores. Parta da tabela de sistemas de `projeto.md`
   - Decisões que parecem estranhas e por que foram tomadas
   - Pendências, dívidas e riscos conhecidos
   - Pessoas e quem procurar para cada assunto
4. Marque cada procedimento como "testado em AAAA-MM-DD" ou "não testado". Nunca afirme que testou sem ter executado.
5. Passe o `fde-revisor` e corrija.
6. Registre as ações da passagem: transferir acessos, sessão de acompanhamento e revogação dos acessos do FDE.
