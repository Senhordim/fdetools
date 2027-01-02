#!/usr/bin/env python3
"""Hook PreToolUse: confirma ações com efeito externo e protege as execuções de squads.

É uma trava contra engano, não um sandbox: um comando montado de propósito
(variáveis, scripts) consegue contorná-la.
"""
import json
import os
import re
import sys

from nucleo import EXECUCOES, tr

# Entre o programa e o verbo pode haver opções, mas não outro comando.
MEIO = r"\b[^|;&\n]*?\s"
RISCO = [
    (r"\bgit" + MEIO + r"push\b", tr("envia código para um repositório remoto")),
    (r"\bgh\s+(pr|issue|release|repo|workflow)\s+(create|merge|close|comment|edit|delete|review|run)\b", tr("altera o GitHub")),
    (r"\bkubectl" + MEIO + r"(apply|create|delete|edit|patch|replace|scale|rollout|exec|drain|cordon|set)\b", tr("altera um cluster")),
    (r"\bhelm" + MEIO + r"(install|upgrade|uninstall|rollback)\b", tr("altera um cluster")),
    (r"\b(terraform|tofu)" + MEIO + r"(apply|destroy|import)\b", tr("altera infraestrutura")),
    (r"\b(fly|flyctl|vercel|gcloud|az|railway|heroku)" + MEIO + r"(deploy|delete|destroy|create|update|set|restart|scale)\b", tr("altera um ambiente")),
    (r"\b(npm|pnpm|yarn|docker|podman)" + MEIO + r"(publish|push)\b", tr("publica um artefato")),
    (r"\baws\s+s3\s+(rm|rb|cp|mv|sync|mb)\b", tr("altera dados no S3")),
    (r"\baws" + MEIO + r"(delete|put|create|update|terminate|stop|start|reboot|modify|invoke|run)(-[\w-]+)?\b", tr("altera recursos na AWS")),
    (r"\b(psql|mysql|sqlcmd|sqlite3|bq|clickhouse-client)\b[\s\S]*\b(drop|truncate|alter|delete\s+from|insert\s+into|update\s+\S+\s+set)\b", tr("escreve em um banco de dados")),
    (r"\b(ssh|scp|rsync)\s", tr("acessa outra máquina")),
    (r"\brm\s+(-\w+\s+)*-\w*[rR]", tr("apaga uma pasta inteira")),
]
CURL_ESCRITA = re.compile(r"\bcurl\b.*(-X\s*(POST|PUT|PATCH|DELETE)|--request[ =](POST|PUT|PATCH|DELETE)|\s-d\b|--data|--json|\s-F\b|\s-T\b)", re.S)
URL_LOCAL = re.compile(r"https?://(localhost|127\.0\.0\.1|0\.0\.0\.0)\b")
MCP_LE = {"get", "list", "read", "search", "query", "fetch", "find", "describe", "lookup"}
MCP_ESCREVE = {"send", "create", "update", "delete", "remove", "add", "edit", "post", "reply", "publish",
               "transition", "write", "upload", "deploy", "merge", "restart", "stop", "start", "suspend",
               "schedule", "invite", "share", "move", "archive", "set", "comment"}


SQUAD = re.compile(r"\bfde(\.py)?[\"']?\s+squad\b")
ACEITE = re.compile(r"(^|\s)[\"']?--(accept-sensitive|aceitar-sensiveis)\b")
DECISAO = re.compile(SQUAD.pattern + r"\s+(approve|reject|aprovar|rejeitar)\b")
SO_LEEM = {"cat", "head", "tail", "less", "ls", "wc", "grep", "diff", "cd", "fde", "echo", "printf", "jq", "cut", "stat", "pwd"}


def responder(decisao, motivo):
    print(json.dumps({"hookSpecificOutput": {
        "hookEventName": "PreToolUse",
        "permissionDecision": decisao,
        "permissionDecisionReason": motivo,
    }}, ensure_ascii=False))
    sys.exit(0)


def _em_execucoes(caminho, cwd):
    real = os.path.realpath(os.path.join(cwd, os.path.expanduser(caminho)))
    base = os.path.realpath(EXECUCOES)
    return real == base or real.startswith(base + os.sep)


def _toca_execucoes(comando, cwd):
    """O comando alcança a pasta de execuções, mesmo por caminho relativo ou depois de um cd?"""
    if ".fdetools/execucoes" in comando:
        return True
    pastas = [cwd]
    for m in re.finditer(r"\bcd\s+(\"[^\"]+\"|'[^']+'|[^\s;&|]+)", comando):
        pastas.append(os.path.join(pastas[-1], os.path.expanduser(m[1].strip("'\""))))
    citados = re.findall(r"[^\s\"'()=;|&<>]*execucoes[^\s\"'()=;|&<>]*", comando)
    return any(_em_execucoes(c, p) for p in pastas for c in [".", *citados])


def _so_le(comando):
    """Todos os programas do comando são de leitura e nada é redirecionado para arquivo?"""
    comando = re.sub(r"\d?>&\d|\d?>\s*/dev/null", "", comando)
    if re.search(r">|\$\(|`|<\(", comando):
        return False
    programas = [parte.split()[0] for parte in re.split(r"[|;&\n]+", comando) if parte.split()]
    return all(os.path.basename(p.strip("'\"")) in SO_LEEM for p in programas)


def checar_squads(ferramenta, entrada, cwd):
    aviso = tr("As execuções só mudam pelo motor. Para decidir, use .fdetools/fde squad approve ou reject, com o ok da pessoa.")
    if ferramenta != "Bash":
        caminho = entrada.get("file_path") or entrada.get("notebook_path")
        if ferramenta in ("Write", "Edit", "NotebookEdit") and caminho and _em_execucoes(caminho, cwd):
            responder("deny", aviso)
        return
    comando = entrada.get("command", "")
    if os.environ.get("FDE_AGENTE") and SQUAD.search(comando):
        responder("deny", tr("Agentes do motor não comandam squads."))
    if _toca_execucoes(comando, cwd) and not _so_le(comando):
        responder("deny", aviso)
    if DECISAO.search(comando):
        responder("ask", tr("fdetools: esta decisão é sua. Confirme só depois de ler o que o checkpoint pede."))
    if SQUAD.search(comando) and ACEITE.search(comando):
        responder("ask", tr("fdetools: este comando aceita segredos ou dados pessoais como estão. A decisão é sua."))


def checar_risco(ferramenta, entrada):
    if ferramenta == "Bash":
        comando = entrada.get("command", "")
        for padrao, motivo in RISCO:
            if re.search(padrao, comando, re.I):
                responder("ask", tr("fdetools: este comando {motivo}.", motivo=motivo))
        if CURL_ESCRITA.search(comando) and not URL_LOCAL.search(comando):
            responder("ask", tr("fdetools: este comando envia dados para um serviço externo."))
    elif ferramenta.startswith("mcp__"):
        nome = re.sub(r"([a-z])([A-Z])", r"\1_\2", ferramenta.split("__")[-1]).lower()
        palavras = set(re.split(r"[_-]+", nome))
        if palavras & MCP_ESCREVE and not palavras & MCP_LE:
            responder("ask", tr("fdetools: esta ferramenta altera um sistema externo."))


if __name__ == "__main__":
    try:
        evento = json.load(sys.stdin)
        ferramenta, entrada = evento["tool_name"], evento.get("tool_input") or {}
        checar_squads(ferramenta, entrada, evento.get("cwd") or os.getcwd())
        checar_risco(ferramenta, entrada)
    except Exception as e:  # trava quebrada bloqueia, em vez de liberar em silêncio
        print(tr("Trava do fdetools falhou ({e!r}); ação bloqueada.", e=e), file=sys.stderr)
        sys.exit(2)
