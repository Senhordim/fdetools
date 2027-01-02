#!/usr/bin/env python3
"""CLI do fdetools: ações, decisões e squads do projeto."""
import argparse
import os
import re
import sys
from datetime import date, timedelta

import squad_cli
from nucleo import BASE, REGISTROS, Erro, garantir_registros, limpar, validar_data

ACAO = re.compile(r"^- \[( |x)\] (A-\d+) \| (.*?) \| (.*?) \| (.*?) \| (.*)$")


ACESSOS = {"aprovado", "pendente", "negado", "a confirmar"}


def ler_acoes():
    """Devolve (ações, linhas de checklist que não seguem o formato)."""
    acoes, ilegiveis = [], []
    for linha in (REGISTROS / "acoes.md").read_text(encoding="utf-8").splitlines():
        m = ACAO.match(linha)
        if m:
            feito, id_, dono, prazo, texto, origem = m.groups()
            try:
                quando = None if prazo == "-" else validar_data(prazo)
            except Erro:
                ilegiveis.append(linha)
                continue
            acoes.append({"feita": feito == "x", "id": id_, "dono": dono,
                          "prazo": quando, "texto": texto, "origem": origem})
        elif linha.lstrip().startswith("- ["):
            ilegiveis.append(linha)
    return acoes, ilegiveis


def _celulas(linha):
    return [c.replace("\\|", "|").strip().strip("*") for c in re.split(r"(?<!\\)\|", re.sub(r"^\||(?<!\\)\|$", "", linha.strip()))]


def ler_acessos():
    """Devolve (sistemas da tabela de projeto.md, linhas fora do formato). As colunas são achadas pelo nome."""
    sistemas, ilegiveis, colunas = [], [], None
    texto = (REGISTROS / "projeto.md").read_text(encoding="utf-8", errors="replace")
    texto = re.sub(r"<!--.*?-->|^ {0,3}(```|~~~).*?^ {0,3}\1", "", texto, flags=re.S | re.M)  # exemplos não contam
    for linha in texto.splitlines():
        if "|" not in linha:
            colunas = None
            continue
        celulas = _celulas(linha)
        if colunas is None:
            colunas = [{"sistemas": "sistema", "acessos": "acesso"}.get(c.lower(), c.lower()) for c in celulas]
            continue
        if not {"sistema", "acesso"} <= set(colunas) or not "".join(celulas).strip(":- "):
            continue
        x = dict(zip(colunas, celulas))
        desde = x.get("desde", "").lower()
        try:
            x["desde"] = None if desde in ("", "-", "–", "—", "a confirmar") else validar_data(desde)
        except Erro:
            x["desde"] = ""
        x["acesso"] = x.get("acesso", "fora").lower() or "a confirmar"  # a linha pode acabar antes das últimas colunas
        if len(celulas) > len(colunas) or x["acesso"] not in ACESSOS or x["desde"] == "" or not x["sistema"]:
            ilegiveis.append(linha)
        else:
            sistemas.append(x)
    return sistemas, ilegiveis


def mostrar_acesso(x, hoje):
    dias = (hoje - x["desde"]).days if x["desde"] else None
    espera = "sem data" if dias is None else f"desde {x['desde']}" if dias < 0 else f"há {dias} dia{'' if dias == 1 else 's'}"
    return f"  {x['sistema']}  [{x.get('dono') or 'dono a confirmar'}] {espera}"


def proximo_id(arquivo, letra):
    usados = [int(n) for n in re.findall(rf"\b{letra}-(\d+)\b", arquivo.read_text(encoding="utf-8"))]
    return f"{letra}-{max(usados, default=0) + 1:03d}"


def anexar(arquivo, bloco):
    atual = arquivo.read_text(encoding="utf-8")
    arquivo.write_text(atual.rstrip("\n") + "\n" + bloco + "\n", encoding="utf-8")


def mostrar(a):
    prazo = a["prazo"].isoformat() if a["prazo"] else "sem prazo"
    origem = f" (origem: {a['origem']})" if a["origem"] != "-" else ""
    return f"  {a['id']}  {prazo}  [{a['dono']}] {a['texto']}{origem}"


def avisar_ilegiveis(linhas, arquivo="acoes.md"):
    if linhas:
        print(f"\nATENÇÃO: linhas de {arquivo} fora do formato (não entram nas contas):")
        print("\n".join(f"  {l}" for l in linhas))


def cmd_acao_add(a):
    texto = limpar(a.texto)
    if not texto:
        raise Erro("Descreva a ação.")
    prazo = validar_data(a.prazo).isoformat() if a.prazo else "-"
    arq = REGISTROS / "acoes.md"
    id_ = proximo_id(arq, "A")
    anexar(arq, f"- [ ] {id_} | {limpar(a.dono) or 'eu'} | {prazo} | {texto} | {limpar(a.origem) or '-'}")
    print(f"{id_} registrada")


def cmd_acao_feita(a):
    arq = REGISTROS / "acoes.md"
    linhas = arq.read_text(encoding="utf-8").splitlines()
    for i, linha in enumerate(linhas):
        m = ACAO.match(linha)
        if m and m.group(2) == a.id.upper():
            linhas[i] = linha.replace("- [ ]", "- [x]", 1)
            arq.write_text("\n".join(linhas) + "\n", encoding="utf-8")
            print(f"{a.id.upper()} concluída")
            return
    raise Erro(f"Ação {a.id} não encontrada.")


def cmd_acao_lista(a):
    acoes, ilegiveis = ler_acoes()
    abertas = [x for x in acoes if not x["feita"]]
    print("\n".join(mostrar(x) for x in abertas) or "Nenhuma ação aberta.")
    avisar_ilegiveis(ilegiveis)


def cmd_decisao(a):
    arq = REGISTROS / "decisoes.md"
    id_ = proximo_id(arq, "D")
    anexar(arq, f"\n## {id_} · {date.today()} · {limpar(a.texto)}\n\n"
                f"- **Motivo:** {limpar(a.motivo) or 'não informado'}\n"
                f"- **Quem decidiu:** {limpar(a.quem) or 'não informado'}\n"
                f"- **Origem:** {limpar(a.origem) or 'não informada'}")
    print(f"{id_} registrada")


def cmd_resumo(a):
    hoje = validar_data(a.hoje) if a.hoje else date.today()
    acoes, ilegiveis = ler_acoes()
    abertas = [x for x in acoes if not x["feita"]]
    limite = hoje + timedelta(days=7)
    com_prazo = sorted((x for x in abertas if x["prazo"]), key=lambda x: x["prazo"])
    grupos = [
        ("ATRASADAS", [x for x in com_prazo if x["prazo"] < hoje]),
        ("HOJE", [x for x in com_prazo if x["prazo"] == hoje]),
        ("PRÓXIMOS 7 DIAS", [x for x in com_prazo if hoje < x["prazo"] <= limite]),
        ("DEPOIS", [x for x in com_prazo if x["prazo"] > limite]),
        ("SEM PRAZO", [x for x in abertas if not x["prazo"]]),
    ]
    print(f"Hoje: {hoje} | {len(abertas)} ações abertas")
    for titulo, itens in grupos:
        if itens:
            print(f"\n{titulo}")
            print("\n".join(mostrar(x) for x in itens))
    sistemas, fora = ler_acessos()
    pendentes = sorted((x for x in sistemas if x["acesso"] == "pendente"), key=lambda x: x["desde"] or date.max)
    if pendentes:
        print("\nACESSOS PENDENTES")
        print("\n".join(mostrar_acesso(x, hoje) for x in pendentes))
    avisar_ilegiveis(ilegiveis)
    avisar_ilegiveis(fora, "projeto.md")


def cmd_sessao(a):
    """Chamado pelo hook SessionStart: o que for impresso entra no contexto."""
    if os.environ.get("FDE_AGENTE"):
        return  # o motor já põe as regras no pedido de cada agente
    print((BASE / "regras.md").read_text(encoding="utf-8"))
    print("# Situação do projeto\n")
    a.hoje = None
    cmd_resumo(a)


def cmd_board(a):
    import board  # só aqui: os outros comandos não precisam de um servidor
    board.servir(a.porta, abrir=not a.sem_abrir)


# Nomes até a versão 0.2.0. Continuam valendo, sem aparecer na ajuda.
COMANDOS_ANTIGOS = {"resumo": "summary", "acao": "action", "decisao": "decision", "sessao": "session"}
SUBCOMANDOS_ANTIGOS = {
    "action": {"feita": "done", "lista": "list"},
    "squad": {"lista": "list", "validar": "validate", "rodar": "run", "continuar": "continue", "aprovar": "approve",
              "rejeitar": "reject", "cancelar": "cancel"},
}
OPCOES_ANTIGAS = {
    "--hoje": "--today", "--motivo": "--reason", "--quem": "--by", "--origem": "--source", "--dono": "--owner", "--prazo": "--due",
    "--porta": "--port", "--sem-abrir": "--no-open", "--anexo": "--attach", "--limite": "--limit", "--resposta": "--answer",
    "--orientacao": "--guidance", "--passo": "--step", "--mascarar": "--mask", "--aceitar-sensiveis": "--accept-sensitive",
}


def nomes_novos(args):
    """Troca os nomes antigos pelos atuais. Textos da pessoa não mudam: só o comando, o subcomando e as opções."""
    args = list(args)
    if args:
        args[0] = COMANDOS_ANTIGOS.get(args[0], args[0])
    if len(args) > 1:
        args[1] = SUBCOMANDOS_ANTIGOS.get(args[0], {}).get(args[1], args[1])
    for i, a in enumerate(args):
        if a == "--":
            break
        nome, igual, valor = a.partition("=")
        args[i] = OPCOES_ANTIGAS.get(nome, nome) + igual + valor
    return args


def montar_parser():
    ap = argparse.ArgumentParser(prog=".fdetools/fde", description="Ações, decisões e squads do projeto.")
    sub = ap.add_subparsers(dest="cmd", required=True)

    def comando(pai, nome, func, ajuda, *args):
        c = pai.add_parser(nome, help=ajuda)
        for opcao, destino in args:
            opcional = {"dest": destino} if opcao.startswith("-") else {}
            c.add_argument(opcao if opcional else destino, metavar=opcao.strip("-").upper() if opcional else opcao, **opcional)
        c.set_defaults(func=func)
        return c

    origem = ("--source", "origem")
    comando(sub, "summary", cmd_resumo, "ações abertas, por prazo, e acessos pendentes", ("--today", "hoje"))
    comando(sub, "decision", cmd_decisao, "registra uma decisão", ("text", "texto"), ("--reason", "motivo"), ("--by", "quem"), origem)
    comando(sub, "session", cmd_sessao, "regras e situação, para o início da conversa")
    comando(sub, "board", cmd_board, "mostra os agentes trabalhando, no navegador", ("--port", "porta")).add_argument(
        "--no-open", dest="sem_abrir", action="store_true", help="só mostra o endereço")
    acao = sub.add_parser("action", help="ações do projeto").add_subparsers(dest="sub", required=True)
    comando(acao, "add", cmd_acao_add, "registra uma ação", ("text", "texto"), ("--owner", "dono"), ("--due", "prazo"), origem)
    comando(acao, "done", cmd_acao_feita, "conclui uma ação", ("id", "id"))
    comando(acao, "list", cmd_acao_lista, "lista as ações abertas")
    squad_cli.registrar(sub)
    return ap


if __name__ == "__main__":
    args = montar_parser().parse_args(nomes_novos(sys.argv[1:]))
    try:
        garantir_registros()
        args.func(args)
    except (Erro, OSError) as e:
        print(f"Erro: {e}", file=sys.stderr)
        sys.exit(1)
    except KeyboardInterrupt:
        print("\nInterrompido. O que terminou está salvo. Para retomar: .fdetools/fde squad continue", file=sys.stderr)
        sys.exit(130)
