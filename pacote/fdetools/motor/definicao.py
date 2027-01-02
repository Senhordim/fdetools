"""Lê e valida a definição de uma squad (squad.json)."""
import json
import re

from nucleo import FDE, Erro, tr

SQUAD = {"nome", "descricao", "entrada", "limite_usd", "codigo", "passos"}
AGENTE = {"id", "agente", "depende", "requer_codigo", "revisa", "produz", "para_cada", "revisor"}
CHECKPOINT = {"id", "checkpoint", "depende", "aceita_resposta", "publica"}


def carregar(pasta_squad, pasta_agentes):
    """Devolve a definição com os padrões aplicados, ou levanta Erro com todos os problemas."""
    arquivo = pasta_squad / "squad.json"
    if not arquivo.is_file():
        raise Erro(tr("Squad '{name}' não existe. Veja as disponíveis: {FDE} list", name=pasta_squad.name, FDE=FDE))
    try:
        d = json.loads(arquivo.read_text(encoding="utf-8"))
    except json.JSONDecodeError as e:
        raise Erro(tr("squad.json malformado na linha {lineno}: {msg}", lineno=e.lineno, msg=e.msg)) from None
    if not isinstance(d, dict):
        raise Erro(tr("squad.json precisa ser um objeto."))

    problemas = _problemas_da_squad(d)
    if not any("passos" in p for p in problemas):
        d["passos"] = [_com_padroes(p) for p in d["passos"]]
        problemas += _problemas_dos_passos(d["passos"], pasta_squad, pasta_agentes)
        if d.get("codigo") != "obrigatorio" and any(p.get("para_cada") for p in d["passos"]):
            problemas.append(tr('codigo: use "obrigatorio", porque há um passo com para_cada'))
    if problemas:
        raise Erro(tr("A squad '{name}' tem problemas:\n", name=pasta_squad.name) + "\n".join(f"  - {p}" for p in problemas))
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
               else {"depende": [], "requer_codigo": False, "revisa": None, "produz": None,
                     "para_cada": None, "revisor": None})
    return {**padroes, **p}


def _problemas_da_squad(d):
    erros = [tr("campo desconhecido: {c}", c=c) for c in sorted(set(d) - SQUAD)]
    for campo in ("nome", "descricao", "entrada"):
        if not isinstance(d.get(campo), str) or not d[campo].strip():
            erros.append(tr("{campo}: escreva um texto", campo=campo))
    limite = d.get("limite_usd")
    if isinstance(limite, bool) or not isinstance(limite, (int, float)) or limite <= 0:
        erros.append(tr("limite_usd: use um número maior que zero"))
    if d.get("codigo", "opcional") not in ("opcional", "obrigatorio"):
        erros.append(tr("codigo: use opcional ou obrigatorio"))
    passos = d.get("passos")
    if not isinstance(passos, list) or not passos:
        erros.append(tr("passos: inclua ao menos um passo"))
    elif not all(isinstance(p, dict) for p in passos):
        erros.append(tr("passos: cada passo precisa ser um objeto"))
    return erros


def _problemas_dos_passos(passos, pasta_squad, pasta_agentes):
    erros = []
    ids = [p.get("id") for p in passos]
    por_id = {}
    for p in passos:
        i = p.get("id")
        if not isinstance(i, str) or not re.fullmatch(r"[a-z0-9][a-z0-9-]*", i) or i == "anexos":
            erros.append(tr("id inválido: {i!r}. Use minúsculas sem acento, números e hífen ('anexos' é reservado)", i=i))
        elif i in por_id:
            erros.append(tr("id repetido: {i}", i=i))
        else:
            por_id[i] = p
        erros += _problemas_do_formato(p, pasta_squad, pasta_agentes)
    if erros:
        return erros  # as relações só fazem sentido com cada passo bem formado

    for p in passos:
        erros += [tr("{id}: depende de '{d}', que não existe", id=p['id'], d=d) for d in p["depende"] if d not in por_id]
    if erros:
        return erros
    ciclo = _presos_em_ciclo(passos)
    if ciclo:
        return [tr("há um ciclo entre os passos: {x}", x=', '.join(ciclo))]

    definicao = {"passos": passos}
    construtores = [p["id"] for p in passos if p.get("para_cada")]
    if len(construtores) > 1:
        erros.append(tr("{x}: use um só passo com para_cada, porque há uma cópia de trabalho por execução", x=', '.join(construtores)))
    revisados = {}
    for p in passos:
        alvo = p.get("revisa")
        if alvo:
            if alvo not in p["depende"]:
                erros.append(tr("{id}: revisa '{alvo}', que precisa estar em depende", id=p['id'], alvo=alvo))
            elif "checkpoint" in por_id[alvo] or por_id[alvo]["revisa"]:
                erros.append(tr("{id}: revisa '{alvo}', que é checkpoint ou revisor", id=p['id'], alvo=alvo))
            elif alvo in revisados:
                erros.append(tr("{id}: '{alvo}' já é revisado por '{x}'", id=p['id'], alvo=alvo, x=revisados[alvo]))
            revisados.setdefault(alvo, p["id"])
        if p.get("para_cada"):
            erros += _problemas_do_para_cada(definicao, por_id, p)
        for origem in p.get("publica", {}):
            if origem not in ids or origem not in ancestrais(definicao, p["id"]):
                erros.append(tr("{id}: publica '{origem}', que não vem antes dele", id=p['id'], origem=origem))
    return erros


def _problemas_do_para_cada(definicao, por_id, p):
    plano, anteriores = p["para_cada"], ancestrais(definicao, p["id"])
    if plano not in anteriores or por_id[plano].get("produz") != "tarefas":
        return [tr("{id}: para_cada aponta para '{plano}', que precisa vir antes e ter \"produz\": \"tarefas\"", id=p['id'], plano=plano)]
    if not any("checkpoint" in por_id[c] and plano in ancestrais(definicao, c) for c in anteriores):
        return [tr("{id}: falta um checkpoint entre '{plano}' e este passo, para a pessoa aprovar os comandos", id=p['id'], plano=plano)]
    return []


def plano_invalido(d):
    """Diz o que falta em uma lista de tarefas vinda de um agente; vazio se está boa."""
    def texto(v):
        return isinstance(v, str) and bool(v.strip())

    tarefas, comandos = d.get("tarefas"), d.get("comandos")
    if not isinstance(tarefas, list) or not tarefas:
        return tr("O plano veio sem tarefas.")
    for t in tarefas:
        if not (isinstance(t, dict) and all(texto(t.get(c)) for c in ("titulo", "descricao", "pronto_quando"))
                and isinstance(t.get("arquivos"), list)):
            return tr("O plano tem uma tarefa incompleta.")
    if not (isinstance(comandos, dict) and texto(comandos.get("testar")) and isinstance(comandos.get("preparar"), str)):
        return tr("O plano veio sem o comando de testes.")
    if not isinstance(d.get("tem_testes"), bool):
        return tr("O plano não diz se o projeto já tem testes.")
    return ""


def plano_em_texto(d):
    """O que será executado, para a pessoa aprovar exatamente isso."""
    linhas = [tr("## Tarefas que serão executadas")]
    for n, t in enumerate(d["tarefas"], 1):
        linhas += ["", f"### {n}. {t['titulo']}", "", t["descricao"], "", tr("**Pronto quando:** {pronto_quando}", pronto_quando=t['pronto_quando'])]
        if t["arquivos"]:
            linhas += ["", tr("**Arquivos:** ") + ", ".join(f"`{a}`" for a in t["arquivos"])]
    c = d["comandos"]
    linhas += ["", tr("## Comandos que o motor vai rodar"), "",
               tr("- Preparar (uma vez, com rede): `{preparar}`", preparar=c['preparar']) if c["preparar"].strip() else tr("- Preparar: nada"),
               tr("- Testar (a cada tarefa, sem rede): `{testar}`", testar=c['testar']),
               tr("- O projeto já tem testes: sim") if d["tem_testes"] else tr("- O projeto já tem testes: não")]
    return "\n".join(linhas)


def _problemas_do_formato(p, pasta_squad, pasta_agentes):
    i, erros = p.get("id"), []
    if ("agente" in p) == ("checkpoint" in p):
        return [tr("{i}: informe agente ou checkpoint, um dos dois", i=i)]
    campos = CHECKPOINT if "checkpoint" in p else AGENTE
    erros += [tr("{i}: campo desconhecido: {c}", i=i, c=c) for c in sorted(set(p) - campos)]
    if not isinstance(p["depende"], list) or not all(isinstance(d, str) for d in p["depende"]):
        erros.append(tr("{i}: depende precisa ser uma lista de ids", i=i))
    if "checkpoint" in p:
        if not isinstance(p["checkpoint"], str) or not p["checkpoint"].strip():
            erros.append(tr("{i}: escreva a pergunta do checkpoint", i=i))
        if not isinstance(p["aceita_resposta"], bool):
            erros.append(tr("{i}: aceita_resposta precisa ser true ou false", i=i))
        if not isinstance(p["publica"], dict):
            erros.append(tr("{i}: publica precisa ser um objeto passo -> arquivo", i=i))
        else:
            erros += [tr("{i}: nome de arquivo inválido em publica: {n}", i=i, n=n) for n in p["publica"].values()
                      if not isinstance(n, str) or not re.fullmatch(r"[\w-]+\.md", n)]
        return erros
    if not isinstance(p["requer_codigo"], bool):
        erros.append(tr("{i}: requer_codigo precisa ser true ou false", i=i))
    if p["revisa"] is not None and not isinstance(p["revisa"], str):
        erros.append(tr("{i}: revisa precisa ser o id de um passo", i=i))
    if p["agente"] == "fde-programador" and not p["para_cada"]:
        erros.append(tr("{i}: fde-programador escreve código e só pode ser usado com para_cada", i=i))
    if p["produz"] not in (None, "tarefas"):
        erros.append(tr("{i}: produz só aceita \"tarefas\"", i=i))
    if p["para_cada"] is not None and not isinstance(p["para_cada"], str):
        erros.append(tr("{i}: para_cada precisa ser o id de um passo", i=i))
    if bool(p["para_cada"]) != bool(p["revisor"]):
        erros.append(tr("{i}: para_cada e revisor andam juntos", i=i))
    elif p["revisor"] and not (pasta_agentes / f"{p['revisor']}.md").is_file():
        erros.append(tr("{i}: revisor '{revisor}' não existe em .claude/agents/", i=i, revisor=p['revisor']))
    if not isinstance(p["agente"], str) or not (pasta_agentes / f"{p['agente']}.md").is_file():
        erros.append(tr("{i}: agente '{agente}' não existe em .claude/agents/", i=i, agente=p['agente']))
    if isinstance(i, str) and not (pasta_squad / "passos" / f"{i}.md").is_file():
        erros.append(tr("{i}: falta a instrução passos/{i}.md", i=i))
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
