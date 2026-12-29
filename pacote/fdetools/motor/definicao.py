"""Lê e valida a definição de uma squad (squad.json)."""
import json
import re

from nucleo import Erro

SQUAD = {"nome", "descricao", "entrada", "limite_usd", "codigo", "passos"}
AGENTE = {"id", "agente", "depende", "requer_codigo", "revisa"}
CHECKPOINT = {"id", "checkpoint", "depende", "aceita_resposta", "publica"}


def carregar(pasta_squad, pasta_agentes):
    """Devolve a definição com os padrões aplicados, ou levanta Erro com todos os problemas."""
    arquivo = pasta_squad / "squad.json"
    if not arquivo.is_file():
        raise Erro(f"Squad '{pasta_squad.name}' não existe. Veja as disponíveis: .fdetools/fde squad lista")
    try:
        d = json.loads(arquivo.read_text(encoding="utf-8"))
    except json.JSONDecodeError as e:
        raise Erro(f"squad.json malformado na linha {e.lineno}: {e.msg}") from None
    if not isinstance(d, dict):
        raise Erro("squad.json precisa ser um objeto.")

    problemas = _problemas_da_squad(d)
    if not any("passos" in p for p in problemas):
        d["passos"] = [_com_padroes(p) for p in d["passos"]]
        problemas += _problemas_dos_passos(d["passos"], pasta_squad, pasta_agentes)
    if problemas:
        raise Erro(f"A squad '{pasta_squad.name}' tem problemas:\n" + "\n".join(f"  - {p}" for p in problemas))
    d.setdefault("codigo", "opcional")
    for p in d["passos"]:
        if "agente" in p:  # o texto vai junto: editar a squad não muda execuções em curso
            p["instrucao"] = (pasta_squad / "passos" / f"{p['id']}.md").read_text(encoding="utf-8")
    return d


def passo(definicao, passo_id):
    return next(p for p in definicao["passos"] if p["id"] == passo_id)


def ancestrais(definicao, passo_id):
    """Tudo de que o passo depende, direta ou indiretamente, na ordem do arquivo."""
    achados, fila = set(), list(passo(definicao, passo_id)["depende"])
    while fila:
        atual = fila.pop()
        if atual not in achados:
            achados.add(atual)
            fila += passo(definicao, atual)["depende"]
    return [p["id"] for p in definicao["passos"] if p["id"] in achados]


def dependentes(definicao, passo_id):
    return {p["id"] for p in definicao["passos"] if passo_id in ancestrais(definicao, p["id"])}


def _com_padroes(p):
    padroes = ({"depende": [], "aceita_resposta": False, "publica": {}} if "checkpoint" in p
               else {"depende": [], "requer_codigo": False, "revisa": None})
    return {**padroes, **p}


def _problemas_da_squad(d):
    erros = [f"campo desconhecido: {c}" for c in sorted(set(d) - SQUAD)]
    for campo in ("nome", "descricao", "entrada"):
        if not isinstance(d.get(campo), str) or not d[campo].strip():
            erros.append(f"{campo}: escreva um texto")
    limite = d.get("limite_usd")
    if isinstance(limite, bool) or not isinstance(limite, (int, float)) or limite <= 0:
        erros.append("limite_usd: use um número maior que zero")
    if d.get("codigo", "opcional") not in ("opcional", "obrigatorio"):
        erros.append("codigo: use opcional ou obrigatorio")
    passos = d.get("passos")
    if not isinstance(passos, list) or not passos:
        erros.append("passos: inclua ao menos um passo")
    elif not all(isinstance(p, dict) for p in passos):
        erros.append("passos: cada passo precisa ser um objeto")
    return erros


def _problemas_dos_passos(passos, pasta_squad, pasta_agentes):
    erros = []
    ids = [p.get("id") for p in passos]
    por_id = {}
    for p in passos:
        i = p.get("id")
        if not isinstance(i, str) or not re.fullmatch(r"[a-z0-9][a-z0-9-]*", i) or i == "anexos":
            erros.append(f"id inválido: {i!r}. Use minúsculas sem acento, números e hífen ('anexos' é reservado)")
        elif i in por_id:
            erros.append(f"id repetido: {i}")
        else:
            por_id[i] = p
        erros += _problemas_do_formato(p, pasta_squad, pasta_agentes)
    if erros:
        return erros  # as relações só fazem sentido com cada passo bem formado

    for p in passos:
        erros += [f"{p['id']}: depende de '{d}', que não existe" for d in p["depende"] if d not in por_id]
    if erros:
        return erros
    ciclo = _presos_em_ciclo(passos)
    if ciclo:
        return [f"há um ciclo entre os passos: {', '.join(ciclo)}"]

    definicao = {"passos": passos}
    revisados = {}
    for p in passos:
        alvo = p.get("revisa")
        if alvo:
            if alvo not in p["depende"]:
                erros.append(f"{p['id']}: revisa '{alvo}', que precisa estar em depende")
            elif "checkpoint" in por_id[alvo] or por_id[alvo]["revisa"]:
                erros.append(f"{p['id']}: revisa '{alvo}', que é checkpoint ou revisor")
            elif alvo in revisados:
                erros.append(f"{p['id']}: '{alvo}' já é revisado por '{revisados[alvo]}'")
            revisados.setdefault(alvo, p["id"])
        for origem in p.get("publica", {}):
            if origem not in ids or origem not in ancestrais(definicao, p["id"]):
                erros.append(f"{p['id']}: publica '{origem}', que não vem antes dele")
    return erros


def _problemas_do_formato(p, pasta_squad, pasta_agentes):
    i, erros = p.get("id"), []
    if ("agente" in p) == ("checkpoint" in p):
        return [f"{i}: informe agente ou checkpoint, um dos dois"]
    campos = CHECKPOINT if "checkpoint" in p else AGENTE
    erros += [f"{i}: campo desconhecido: {c}" for c in sorted(set(p) - campos)]
    if not isinstance(p["depende"], list) or not all(isinstance(d, str) for d in p["depende"]):
        erros.append(f"{i}: depende precisa ser uma lista de ids")
    if "checkpoint" in p:
        if not isinstance(p["checkpoint"], str) or not p["checkpoint"].strip():
            erros.append(f"{i}: escreva a pergunta do checkpoint")
        if not isinstance(p["aceita_resposta"], bool):
            erros.append(f"{i}: aceita_resposta precisa ser true ou false")
        if not isinstance(p["publica"], dict):
            erros.append(f"{i}: publica precisa ser um objeto passo -> arquivo")
        else:
            erros += [f"{i}: nome de arquivo inválido em publica: {n}" for n in p["publica"].values()
                      if not isinstance(n, str) or not re.fullmatch(r"[\w-]+\.md", n)]
        return erros
    if not isinstance(p["requer_codigo"], bool):
        erros.append(f"{i}: requer_codigo precisa ser true ou false")
    if p["revisa"] is not None and not isinstance(p["revisa"], str):
        erros.append(f"{i}: revisa precisa ser o id de um passo")
    if not isinstance(p["agente"], str) or not (pasta_agentes / f"{p['agente']}.md").is_file():
        erros.append(f"{i}: agente '{p['agente']}' não existe em .claude/agents/")
    if isinstance(i, str) and not (pasta_squad / "passos" / f"{i}.md").is_file():
        erros.append(f"{i}: falta a instrução passos/{i}.md")
    return erros


def _presos_em_ciclo(passos):
    restantes = {p["id"]: set(p["depende"]) for p in passos}
    while True:
        livres = {i for i, deps in restantes.items() if not deps & set(restantes)}
        if not livres:
            return [p["id"] for p in passos if p["id"] in restantes]
        for i in livres:
            del restantes[i]
        if not restantes:
            return []
