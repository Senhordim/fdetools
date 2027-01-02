#!/usr/bin/env python3
"""CLI do fdetools: ações, decisões e squads do projeto."""
import argparse
import os
import re
import sys
from datetime import date, timedelta

import squad_cli
from nucleo import BASE, REGISTROS, Erro, garantir_registros, limpar, tr, validar_data

ACAO = re.compile(r"^- \[( |x)\] (A-\d+) \| (.*?) \| (.*?) \| (.*?) \| (.*)$")

# A tabela pode estar em qualquer um dos idiomas, seja qual for o do projeto.
COLUNAS = {"sistemas": "sistema", "acessos": "acesso", "system": "sistema", "systems": "sistema", "access": "acesso", "since": "desde", "owner": "dono"}
ACESSOS = {"aprovado": "aprovado", "pendente": "pendente", "negado": "negado", "a confirmar": "a confirmar",
           "approved": "aprovado", "pending": "pendente", "denied": "negado", "to be confirmed": "a confirmar"}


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
            colunas = [COLUNAS.get(c.lower(), c.lower()) for c in celulas]
            continue
        if not {"sistema", "acesso"} <= set(colunas) or not "".join(celulas).strip(":- "):
            continue
        x = dict(zip(colunas, celulas))
        desde = x.get("desde", "").lower()
        try:
            x["desde"] = None if desde in ("", "-", "–", "—", "a confirmar", "to be confirmed") else validar_data(desde)
        except Erro:
            x["desde"] = ""
        x["acesso"] = ACESSOS.get(x.get("acesso", "fora").lower() or "a confirmar")  # a linha pode acabar antes das últimas colunas
        if len(celulas) > len(colunas) or not x["acesso"] or x["desde"] == "" or not x["sistema"]:
            ilegiveis.append(linha)
        else:
            sistemas.append(x)
    return sistemas, ilegiveis


def mostrar_acesso(x, hoje):
    dias = (hoje - x["desde"]).days if x["desde"] else None
    espera = (tr("sem data") if dias is None else tr("desde {desde}", desde=x['desde']) if dias < 0 else tr("há 1 dia") if dias == 1 else tr("há {dias} dias", dias=dias))
    dono = x.get("dono") or tr("dono a confirmar")
    return f"  {x['sistema']}  [{dono}] {espera}"


def proximo_id(arquivo, letra):
    usados = [int(n) for n in re.findall(rf"\b{letra}-(\d+)\b", arquivo.read_text(encoding="utf-8"))]
    return f"{letra}-{max(usados, default=0) + 1:03d}"


def anexar(arquivo, bloco):
    atual = arquivo.read_text(encoding="utf-8")
    arquivo.write_text(atual.rstrip("\n") + "\n" + bloco + "\n", encoding="utf-8")


def mostrar(a):
    prazo = a["prazo"].isoformat() if a["prazo"] else tr("sem prazo")
    origem = tr(" (origem: {origem})", origem=a['origem']) if a["origem"] != "-" else ""
    return f"  {a['id']}  {prazo}  [{a['dono']}] {a['texto']}{origem}"


def avisar_ilegiveis(linhas, arquivo="acoes.md"):
    if linhas:
        print(tr("\nATENÇÃO: linhas de {arquivo} fora do formato (não entram nas contas):", arquivo=arquivo))
        print("\n".join(f"  {l}" for l in linhas))


def cmd_acao_add(a):
    texto = limpar(a.texto)
    if not texto:
        raise Erro(tr("Descreva a ação."))
    prazo = validar_data(a.prazo).isoformat() if a.prazo else "-"
    arq = REGISTROS / "acoes.md"
    id_ = proximo_id(arq, "A")
    anexar(arq, f"- [ ] {id_} | {limpar(a.dono) or tr('eu')} | {prazo} | {texto} | {limpar(a.origem) or '-'}")
    print(tr("{id} registrada", id=id_))


def cmd_acao_feita(a):
    arq = REGISTROS / "acoes.md"
    linhas = arq.read_text(encoding="utf-8").splitlines()
    for i, linha in enumerate(linhas):
        m = ACAO.match(linha)
        if m and m.group(2) == a.id.upper():
            linhas[i] = linha.replace("- [ ]", "- [x]", 1)
            arq.write_text("\n".join(linhas) + "\n", encoding="utf-8")
            print(tr("{upper} concluída", upper=a.id.upper()))
            return
    raise Erro(tr("Ação {id} não encontrada.", id=a.id))


def cmd_acao_lista(a):
    acoes, ilegiveis = ler_acoes()
    abertas = [x for x in acoes if not x["feita"]]
    print("\n".join(mostrar(x) for x in abertas) or tr("Nenhuma ação aberta."))
    avisar_ilegiveis(ilegiveis)


def cmd_decisao(a):
    arq = REGISTROS / "decisoes.md"
    id_ = proximo_id(arq, "D")
    anexar(arq, f"\n## {id_} · {date.today()} · {limpar(a.texto)}\n\n" + tr(
        "- **Motivo:** {motivo}\n- **Quem decidiu:** {quem}\n- **Origem:** {origem}",
        **{c: limpar(getattr(a, c)) or tr("não informado") for c in ("motivo", "quem", "origem")}))
    print(tr("{id} registrada", id=id_))


def cmd_resumo(a):
    hoje = validar_data(a.hoje) if a.hoje else date.today()
    acoes, ilegiveis = ler_acoes()
    abertas = [x for x in acoes if not x["feita"]]
    limite = hoje + timedelta(days=7)
    com_prazo = sorted((x for x in abertas if x["prazo"]), key=lambda x: x["prazo"])
    grupos = [
        (tr("ATRASADAS"), [x for x in com_prazo if x["prazo"] < hoje]),
        (tr("HOJE"), [x for x in com_prazo if x["prazo"] == hoje]),
        (tr("PRÓXIMOS 7 DIAS"), [x for x in com_prazo if hoje < x["prazo"] <= limite]),
        (tr("DEPOIS"), [x for x in com_prazo if x["prazo"] > limite]),
        (tr("SEM PRAZO"), [x for x in abertas if not x["prazo"]]),
    ]
    print(tr("Hoje: {hoje} | {len} ações abertas", hoje=hoje, len=len(abertas)))
    for titulo, itens in grupos:
        if itens:
            print(f"\n{titulo}")
            print("\n".join(mostrar(x) for x in itens))
    sistemas, fora = ler_acessos()
    pendentes = sorted((x for x in sistemas if x["acesso"] == "pendente"), key=lambda x: x["desde"] or date.max)
    if pendentes:
        print(tr("\nACESSOS PENDENTES"))
        print("\n".join(mostrar_acesso(x, hoje) for x in pendentes))
    avisar_ilegiveis(ilegiveis)
    avisar_ilegiveis(fora, "projeto.md")


def cmd_sessao(a):
    """Chamado pelo hook SessionStart: o que for impresso entra no contexto."""
    if os.environ.get("FDE_AGENTE"):
        return  # o motor já põe as regras no pedido de cada agente
    print((BASE / "regras.md").read_text(encoding="utf-8"))
    print(tr("# Situação do projeto\n"))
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


def _opcoes_de(parser, args):
    """As opções que o comando escolhido aceita."""
    for a in args[:2]:
        filhos = next((x.choices for x in parser._actions if isinstance(x, argparse._SubParsersAction)), {})
        if a not in filhos:
            break
        parser = filhos[a]
    return parser._option_string_actions


def nomes_novos(args, parser):
    """Troca os nomes antigos pelos atuais. Textos da pessoa não mudam: só o comando, o subcomando e as opções dele."""
    args = list(args)
    if args:
        args[0] = COMANDOS_ANTIGOS.get(args[0], args[0])
    if len(args) > 1:
        args[1] = SUBCOMANDOS_ANTIGOS.get(args[0], {}).get(args[1], args[1])
    aceitas = _opcoes_de(parser, args)
    for i, a in enumerate(args):
        if a == "--":
            break
        nome, igual, valor = a.partition("=")
        if OPCOES_ANTIGAS.get(nome) in aceitas:
            args[i] = OPCOES_ANTIGAS[nome] + igual + valor
    return args


def montar_parser():
    ap = argparse.ArgumentParser(prog=".fdetools/fde", description=tr("Ações, decisões e squads do projeto."))
    sub = ap.add_subparsers(dest="cmd", required=True)

    def comando(pai, nome, func, ajuda, *args):
        c = pai.add_parser(nome, help=ajuda, allow_abbrev=False)
        for opcao, destino in args:
            opcional = {"dest": destino} if opcao.startswith("-") else {}
            c.add_argument(opcao if opcional else destino, metavar=opcao.strip("-").upper() if opcional else opcao, **opcional)
        c.set_defaults(func=func)
        return c

    origem = ("--source", "origem")
    comando(sub, "summary", cmd_resumo, tr("ações abertas, por prazo, e acessos pendentes"), ("--today", "hoje"))
    comando(sub, "decision", cmd_decisao, tr("registra uma decisão"), ("text", "texto"), ("--reason", "motivo"), ("--by", "quem"), origem)
    comando(sub, "session", cmd_sessao, tr("regras e situação, para o início da conversa"))
    comando(sub, "board", cmd_board, tr("mostra os agentes trabalhando, no navegador"), ("--port", "porta")).add_argument(
        "--no-open", dest="sem_abrir", action="store_true", help=tr("só mostra o endereço"))
    acao = sub.add_parser("action", help=tr("ações do projeto")).add_subparsers(dest="sub", required=True)
    comando(acao, "add", cmd_acao_add, tr("registra uma ação"), ("text", "texto"), ("--owner", "dono"), ("--due", "prazo"), origem)
    comando(acao, "done", cmd_acao_feita, tr("conclui uma ação"), ("id", "id"))
    comando(acao, "list", cmd_acao_lista, tr("lista as ações abertas"))
    squad_cli.registrar(sub)
    return ap


if __name__ == "__main__":
    parser = montar_parser()
    args = parser.parse_args(nomes_novos(sys.argv[1:], parser))
    try:
        garantir_registros()
        args.func(args)
    except (Erro, OSError) as e:
        print(tr("Erro: {e}", e=e), file=sys.stderr)
        sys.exit(1)
    except KeyboardInterrupt:
        print(tr("\nInterrompido. O que terminou está salvo. Para retomar: .fdetools/fde squad continue"), file=sys.stderr)
        sys.exit(130)
