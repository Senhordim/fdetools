#!/usr/bin/env python3
"""CLI do fdetools: cliente ativo, ações e decisões. Só biblioteca padrão."""
import argparse
import os
import re
import shutil
import sys
from datetime import date, datetime, timedelta
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
CLIENTES = RAIZ / "clientes"
ARQ_ATIVO = RAIZ / ".fde-ativo"
ACAO = re.compile(r"^- \[( |x)\] (A-\d+) \| (.*?) \| (.*?) \| (.*?) \| (.*)$")


class Erro(Exception):
    pass


def cliente_ativo():
    """FDE_CLIENTE fixa o cliente de uma sessão; sem ela, vale o último `usar`."""
    fixo = os.environ.get("FDE_CLIENTE", "").strip()
    if fixo:
        return fixo
    return ARQ_ATIVO.read_text(encoding="utf-8").strip() if ARQ_ATIVO.exists() else ""


def pasta(slug):
    if not re.fullmatch(r"[a-z0-9][a-z0-9-]*", slug):
        raise Erro(f"Nome inválido: '{slug}'. Use minúsculas, números e hífen.")
    return CLIENTES / slug


def pasta_existente(slug):
    p = pasta(slug)
    if not p.is_dir():
        raise Erro(f"Cliente '{slug}' não existe. Crie com: ./fde novo {slug}")
    return p


def pasta_ativa():
    slug = cliente_ativo()
    if not slug:
        raise Erro("Nenhum cliente ativo. Use: ./fde novo <slug> ou ./fde usar <slug>")
    return pasta_existente(slug)


def limpar(texto):
    return " ".join((texto or "").replace("|", "/").split())


def validar_data(texto):
    try:
        if not re.fullmatch(r"\d{4}-\d{2}-\d{2}", texto):
            raise ValueError
        return datetime.strptime(texto, "%Y-%m-%d").date()
    except ValueError:
        raise Erro(f"Data inválida: '{texto}'. Use AAAA-MM-DD.") from None


def ler_acoes(p):
    """Devolve (ações, linhas de checklist que não seguem o formato)."""
    acoes, ilegiveis = [], []
    for linha in (p / "acoes.md").read_text(encoding="utf-8").splitlines():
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


def avisar_ilegiveis(linhas):
    if linhas:
        print("\nATENÇÃO: linhas de acoes.md fora do formato (não entram nas contas):")
        print("\n".join(f"  {l}" for l in linhas))


def cmd_novo(a):
    p = pasta(a.slug)
    if p.exists():
        raise Erro(f"Cliente '{a.slug}' já existe.")
    shutil.copytree(RAIZ / "modelos" / "cliente", p)
    projeto = p / "projeto.md"
    projeto.write_text(projeto.read_text(encoding="utf-8").replace("{{NOME}}", limpar(a.nome) or a.slug),
                       encoding="utf-8")
    print(f"Criado clientes/{a.slug}/")
    if not cliente_ativo():
        ARQ_ATIVO.write_text(a.slug + "\n", encoding="utf-8")
        print(f"Cliente ativo: {a.slug}")
    else:
        print(f"O ativo continua sendo '{cliente_ativo()}'. Para trocar: ./fde usar {a.slug}")


def cmd_usar(a):
    pasta_existente(a.slug)
    fixo = os.environ.get("FDE_CLIENTE", "").strip()
    if fixo and fixo != a.slug:
        raise Erro(f"Esta sessão está fixa em '{fixo}' pela variável FDE_CLIENTE.")
    ARQ_ATIVO.write_text(a.slug + "\n", encoding="utf-8")
    print(f"Cliente ativo: {a.slug}")


def cmd_ativo(a):
    print(cliente_ativo() or "nenhum")


def cmd_lista(a):
    hoje = validar_data(a.hoje) if a.hoje else date.today()
    pastas = sorted(p for p in CLIENTES.iterdir() if p.is_dir()) if CLIENTES.is_dir() else []
    if not pastas:
        print("Nenhum cliente ainda. Crie com: ./fde novo <slug>")
    for p in pastas:
        abertas = [x for x in ler_acoes(p)[0] if not x["feita"]]
        prazos = [x["prazo"] for x in abertas if x["prazo"]]
        atrasadas = sum(1 for d in prazos if d < hoje)
        futuro = min((d for d in prazos if d >= hoje), default=None)
        marca = "*" if p.name == cliente_ativo() else " "
        print(f"{marca} {p.name}: {len(abertas)} abertas, {atrasadas} atrasadas, "
              f"próximo prazo: {futuro or 'nenhum'}")


def cmd_acao_add(a):
    p = pasta_ativa()
    texto = limpar(a.texto)
    if not texto:
        raise Erro("Descreva a ação.")
    prazo = validar_data(a.prazo).isoformat() if a.prazo else "-"
    arq = p / "acoes.md"
    id_ = proximo_id(arq, "A")
    anexar(arq, f"- [ ] {id_} | {limpar(a.dono) or 'eu'} | {prazo} | {texto} | {limpar(a.origem) or '-'}")
    print(f"{id_} registrada em {p.name}")


def cmd_acao_feita(a):
    arq = pasta_ativa() / "acoes.md"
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
    acoes, ilegiveis = ler_acoes(pasta_ativa())
    abertas = [x for x in acoes if not x["feita"]]
    print("\n".join(mostrar(x) for x in abertas) or "Nenhuma ação aberta.")
    avisar_ilegiveis(ilegiveis)


def cmd_decisao(a):
    arq = pasta_ativa() / "decisoes.md"
    id_ = proximo_id(arq, "D")
    anexar(arq, f"\n## {id_} · {date.today()} · {limpar(a.texto)}\n\n"
                f"- **Motivo:** {limpar(a.motivo) or 'não informado'}\n"
                f"- **Quem decidiu:** {limpar(a.quem) or 'não informado'}\n"
                f"- **Origem:** {limpar(a.origem) or 'não informada'}")
    print(f"{id_} registrada")


def cmd_resumo(a):
    p = pasta_ativa()
    hoje = validar_data(a.hoje) if a.hoje else date.today()
    acoes, ilegiveis = ler_acoes(p)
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
    print(f"Cliente ativo: {p.name} | hoje: {hoje} | {len(abertas)} ações abertas")
    for titulo, itens in grupos:
        if itens:
            print(f"\n{titulo}")
            print("\n".join(mostrar(x) for x in itens))
    avisar_ilegiveis(ilegiveis)


def montar_parser():
    ap = argparse.ArgumentParser(prog="./fde", description=__doc__)
    sub = ap.add_subparsers(dest="cmd", required=True)

    def comando(pai, nome, func, ajuda, *args):
        c = pai.add_parser(nome, help=ajuda)
        for arg in args:
            c.add_argument(arg)
        c.set_defaults(func=func)
        return c

    comando(sub, "novo", cmd_novo, "cria um cliente", "slug", "--nome")
    comando(sub, "usar", cmd_usar, "troca o cliente ativo", "slug")
    comando(sub, "ativo", cmd_ativo, "mostra o cliente ativo")
    comando(sub, "lista", cmd_lista, "contagens de todos os clientes, sem conteúdo", "--hoje")
    comando(sub, "resumo", cmd_resumo, "ações abertas do cliente ativo, por prazo", "--hoje")
    comando(sub, "decisao", cmd_decisao, "registra uma decisão", "texto", "--motivo", "--quem", "--origem")
    acao = sub.add_parser("acao", help="ações do cliente ativo").add_subparsers(dest="sub", required=True)
    comando(acao, "add", cmd_acao_add, "registra uma ação", "texto", "--dono", "--prazo", "--origem")
    comando(acao, "feita", cmd_acao_feita, "conclui uma ação", "id")
    comando(acao, "lista", cmd_acao_lista, "lista as ações abertas")
    return ap


if __name__ == "__main__":
    args = montar_parser().parse_args()
    try:
        args.func(args)
    except Erro as e:
        print(f"Erro: {e}", file=sys.stderr)
        sys.exit(1)
