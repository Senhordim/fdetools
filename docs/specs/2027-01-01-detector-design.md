# Detector de dados sensíveis e mapa de acessos

Situação: aprovado e programado em 2027-01-01. A última seção lista o que mudou durante a programação.

## Intenção

O que entra numa squad é enviado ao modelo, e o que a `construcao` grava vira commit. Hoje só o cuidado da pessoa e dos agentes impede que uma chave ou um CPF passe. Num teste com o Claude simulado, um log com chave da AWS e CPF foi aceito sem aviso, e a mesma chave, escrita no código, foi parar no commit.

À parte, falta de acesso atrasa projetos de FDE, e o `projeto.md` não tem onde acompanhar isso.

**Sucesso:** nenhuma chave de formato conhecido entra numa execução ou num commit sem a pessoa saber; a pessoa consegue usar um log real sem expor clientes; todo acesso pendente aparece no início do dia.

**Seria um fracasso se:** o detector repetisse o valor encontrado; desse tantos alarmes falsos que a pessoa passasse a ignorá-lo; ou desse a impressão de que tudo foi conferido.

## Parte 1: detector

### O que ele procura

| Grupo | O que | Como evita alarme falso |
|---|---|---|
| Segredo | Chaves da AWS, GitHub, Anthropic, OpenAI, Google e Slack; chave privada; senha dentro de URL (`postgres://usuario:senha@...`) | Formato exato do fornecedor. Ignora exemplos de documentação e variáveis (`${SENHA}`) |
| Dado pessoal | CPF e cartão | Dígito verificador. CPF sem pontuação só conta se "cpf" estiver escrito logo antes |

CNPJ fica de fora, por ser público. E-mail e telefone não disparam aviso, porque aparecem em quase todo log.

### Ao entrar na squad

Vale para o pedido, a resposta, o motivo, a orientação e os anexos. Se achar algo, o comando para antes de gravar ou gastar:

```
Erro: há dados sensíveis, e nada foi enviado.
  app.log, linha 12: chave da AWS
  app.log, linhas 12, 40 e mais 31: CPF
Para trocar por marcadores: repita com --mascarar (o arquivo original não muda)
Para enviar como está: repita com --aceitar-sensiveis
```

- **`--mascarar`** grava na execução uma cópia com marcadores. O mesmo valor recebe sempre o mesmo marcador naquele comando (`[CPF-1]`, `[CPF-2]`), para o agente ainda seguir um cliente pelo log. Mascara também e-mails.
- **`--aceitar-sensiveis`** é decisão da pessoa: na conversa, a trava pede confirmação. A execução registra que foi aceito, com tipos e quantidades, sem valores.
- Anexo que não é texto (PDF, planilha, imagem) passa com o aviso "não conferido".

### Antes do commit da `construcao`

Confere só as linhas que a tarefa acrescentou, antes dos testes e da revisão.

- **Segredo:** a tarefa volta ao programador com arquivo, linha e tipo. Conta como devolução: depois de duas, a squad para e pergunta. Se for alarme falso, `continuar --aceitar-sensiveis` libera aqueles achados, e só eles.
- **Dado pessoal:** não bloqueia, porque CPF fictício em teste é comum. Vira aviso no relatório que a pessoa lê ao receber a branch.
- Um valor que já estava no arquivo antes da tarefa não conta como novo.

### Nos documentos

Ao parar para uma decisão, a squad avisa se um documento a aprovar tem dado sensível: `atenção: v1.md tem CPF na linha 12`. É o que evita publicar ou mandar ao cliente algo copiado de um log. Não bloqueia.

### O que ele não cobre

O README dirá isto com clareza:

- o que a pessoa cola direto na conversa, que já foi enviado ao modelo quando o comando roda;
- os arquivos do projeto que os agentes leem (`.env` e chaves continuam bloqueados, como hoje);
- segredos sem formato conhecido, como uma senha solta, além de nomes e endereços.

## Parte 2: mapa de sistemas e acessos

Nova tabela na seção Ambiente do `projeto.md`:

| Sistema | Para que serve | Dono | Acesso | Desde | Dados pessoais |
|---|---|---|---|---|---|
| API de pedidos | Situação das entregas | Ana | pendente | 2027-01-05 | sim |

`Acesso` é `aprovado`, `pendente`, `negado` ou `a confirmar`. `Desde` é a data do pedido ou da resposta. Nunca leva senha: no máximo, onde a credencial está guardada.

- **`.fdetools/fde resumo`** ganha o grupo "ACESSOS PENDENTES", com o dono e há quantos dias. Como o resumo abre cada conversa, a cobrança aparece sozinha.
- **`/fde-inicio`** propõe a tabela a partir do código e da conversa, e a oferece a projetos que ainda não a têm. O `update` não altera o `projeto.md` da pessoa.
- **`/fde-dia`** inclui os pendentes em "Cobrar", com a mensagem pronta.
- **`/fde-reuniao`** propõe atualizar a tabela quando um acesso for combinado ou negado.
- **`/fde-handoff`** e a squad `entrega` a usam para listar os acessos a transferir e a revogar.

Linha fora do formato aparece como aviso, como já acontece em `acoes.md`.

## Como funciona

- `motor/sensiveis.py`, novo: `achar(texto)` devolve tipo e linha; `mascarar(textos)` devolve os textos com marcadores. Só biblioteca padrão, sem rede. Código próprio: a ideia veio do projeto aide, mas nada foi copiado.
- `squad_cli.py` confere as entradas em um ponto único; `construcao.py` confere o diff; `guarda.py` pede confirmação para `--aceitar-sensiveis`; `fde.py` lê a tabela no resumo.
- Nenhuma mensagem, arquivo de estado ou pedido ao programador contém o valor achado.

## Abordagens

| Opção | Troca |
|---|---|
| **Detector próprio, pequeno (recomendada)** | Sem dependências, com regras brasileiras e mensagens em português; cobre menos formatos |
| Ferramenta pronta (gitleaks, Presidio) | Cobre mais, mas exige instalar outro programa em cada máquina, e nem todas conferem CPF |
| Um agente que confere | Acha casos sem formato, mas envia o dado ao modelo para descobrir que não devia enviá-lo |

Para o mapa, a alternativa era um arquivo YAML próprio, como no aide. Uma tabela no `projeto.md` é mais fácil de ler e editar, e os agentes já leem esse arquivo.

## Fora de escopo

- Conferir o histórico do git ou o projeto inteiro.
- Trocar o valor de volta nos documentos: os marcadores ficam.
- Regras configuráveis por projeto. Entram se houver alarme falso de verdade.
- Avaliação das squads com casos conhecidos: fica para outro desenho.

## O que mudou ao programar

- A numeração dos marcadores continua de um comando para o outro e respeita os que já estão no texto. Sem isso, duas pessoas poderiam ser o mesmo `[CPF-1]`.
- Cartão sem separador só conta com a palavra "cartão" ou "card" por perto: 10% dos números de 16 dígitos passam na conta do dígito.
- Senha em URL de servidor local (`localhost`) não dispara aviso.
- Antes do commit, o motor confere também o nome dos arquivos. Arquivo que não é texto é varrido só em busca de chaves e listado no relatório como não conferido.
- O relatório junta os achados de cada tarefa, porque o que uma grava e outra apaga continua no histórico.
- Resumos, pendências, motivos e títulos escritos por agentes têm os valores trocados por marcadores antes de ir para a tela, o estado ou a mensagem do commit.

## Testes

Cada formato, com um exemplo válido e um parecido que não pode disparar. Marcadores estáveis entre pedido e anexos. Recusa antes de criar a execução. Original intacto. Anexo binário, grande e fora de UTF-8. Chave no commit devolvida sem gastar revisão; chave que já existia; liberação de um achado sem liberar outro. Em todos os casos, o valor não aparece na saída, no estado nem no pedido seguinte ao agente. Resumo com tabela ausente, vazia, antiga e com linha errada.
