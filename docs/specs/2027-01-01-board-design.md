# Board: ver os agentes trabalhando

Situação: aprovado. Substitui, só para este caso, o "servidor, interface gráfica" que o desenho do motor deixou fora de escopo.

## Intenção

Uma execução leva minutos, e hoje só se acompanha pelo texto do terminal ou por `squad status`. A pessoa quer ver os agentes trabalhando, como no painel do opensquad.

**Sucesso:** ao olhar a página, a pessoa sabe em segundos quem está trabalhando, quanto já gastou e se a squad espera por ela.

**Seria um fracasso se:** abrir o board atrapalhasse uma execução; ele mostrasse "trabalhando" quando o motor já morreu; ou dados do projeto ficassem acessíveis fora da máquina.

## O que a pessoa usa

`.fdetools/fde board` sobe a página, mostra o endereço e abre o navegador. `Ctrl+C` encerra. Opções: `--porta N` e `--sem-abrir`. Sem `--porta`, usa a 4321 ou a próxima livre.

```
construcao · US$ 3,10 de 10,00 · 12 min            [execução ▾]

✓ contexto → ✓ plano → ✓ revisão → ● construir → ○ revisão final
                                     │
       fde-programador  ● programando, há 2 min
       fde-revisor      ○ esperando
       Tarefas: ✓ 1  ✓ 2  ● 3  ○ 4
```

- Passos em colunas, pela ordem de dependência. Os que rodam em paralelo ficam na mesma coluna.
- Cada passo mostra agente, situação, tempo e custo. Ao clicar: resumo, pendências, devoluções e caminho do documento.
- Parada para decisão, falha ou limite de custo aparece em destaque no topo, com o motivo e o comando para seguir.
- Abre na execução que está rodando; sem nenhuma, na mais recente. Fica nela até ela acabar ou a pessoa trocar. O seletor lista as outras, e as que esperam a pessoa aparecem no topo.
- Sem execuções, a página explica como começar uma e passa a mostrá-la quando surgir.
- Cada situação tem símbolo e texto, não só cor. Segue o tema claro ou escuro do sistema.

## Como funciona

- `motor/board.py`: servidor da biblioteca padrão do Python. `motor/board.html`: uma página só, sem dependências nem acesso à internet.
- A página pergunta o estado ao servidor a cada segundo. O servidor lê `definicao.json`, `estado.json` e `progresso.json`, que o motor já grava de forma atômica. Nunca escreve neles.
- Motor morto: se o estado diz "rodando" e o processo de `trava.pid` não existe ou não segura a trava (o sistema reaproveita números), o board mostra "interrompida" e o comando para continuar.
- Mudança no motor: a `construcao` passa a registrar em `progresso.json` a fase (`preparando`, `conferindo`, `programando`, `testando`, `revisando`), a tarefa e quando ela começou. Execuções antigas, sem esse dado, mostram só "em andamento".
- Segurança: escuta só em `127.0.0.1`, aceita só leitura e recusa pedidos com outro `Host`, para que um site aberto no navegador não leia os dados. Texto de agente entra na página como texto, nunca como HTML.
- `board` entra nos comandos liberados do Claude Code, porque não gasta nem decide. A skill `fde-squad` oferece o board ao rodar uma squad. O README ganha uma seção.

## Abordagens

| Opção | Troca |
|---|---|
| **Quadro de etapas (escolhida pela pessoa)** | Mostra melhor o paralelismo e onde parou; menos lúdico |
| Escritório 2D | Mais divertido, menos informação e mais trabalho; as imagens do opensquad não têm origem nem licença claras |

## Fora de escopo

- Aprovar, rejeitar ou continuar pela página: decisões seguem na conversa.
- Mostrar cada arquivo que o agente lê ou cada comando que roda. Exigiria trocar o modo como o motor chama o Claude Code.
- Ler os documentos dentro da página, ver vários projetos juntos e acesso por outra máquina.

## Testes

Servidor com execuções reais em disco: em andamento, em paralelo, pausada, interrompida, concluída, corrompida e sem nenhuma. Recusa de outro `Host` e de escrita. Porta ocupada. Fases gravadas na ordem certa em uma construção com o Claude falso. Página conferida no navegador, nos dois temas, com texto que contém HTML.
