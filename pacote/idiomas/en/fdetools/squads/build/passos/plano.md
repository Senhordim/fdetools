Divida o pedido em tarefas pequenas para um programador que não viu esta conversa. Use a solução aprovada, se houver uma em `documentos/`, e o levantamento do contexto.

**Tarefas**, na ordem em que serão feitas, uma por vez:
- Cada uma deixa o projeto funcionando e com testes passando. Prefira de uma a cinco; uma basta se o pedido for pequeno
- `titulo`: curto, no estilo das mensagens de commit do repositório
- `descricao`: o que mudar, onde, com nomes de funções e formatos exatos, casos de erro e o exemplo do código a seguir. Não escreva o código inteiro
- `pronto_quando`: comportamento observável que um teste automático comprova, com valores
- `arquivos`: todos os que devem ser criados ou alterados, inclusive os de teste

**Comandos**, exatamente como o repositório os usa:
- `testar`: roda todos os testes que não precisam de rede nem de credencial e falha se algum falhar. Se o projeto não tiver testes, escolha a ferramenta mais simples para a linguagem, marque `tem_testes` como falso e faça da criação do primeiro teste parte da primeira tarefa
- `preparar`: instala as dependências em uma cópia limpa, respeitando o arquivo de versões; vazio se não precisar. Não instale nada fora da pasta do projeto. Em Python, use um `.venv` na pasta e faça `testar` usá-lo

O documento, em até uma página, não repete as tarefas: o motor as acrescenta. Escreva:
1. **O que será entregue** e o que muda para quem usa
2. **Decisões** que você tomou e o motivo
3. **Fora do escopo:** o que alguém poderia esperar e não será feito
4. **Riscos** e como as tarefas os cobrem

Não acrescente melhorias que o pedido não peça. O que depender da pessoa vai em `pendencias`.
