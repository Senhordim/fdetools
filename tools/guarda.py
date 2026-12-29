#!/usr/bin/env python3
"""Hook PreToolUse: isola clientes e pede confirmação para efeitos externos.

É uma trava contra engano, não um sandbox: um comando montado de propósito
(variáveis, scripts, `cd` no meio da linha) consegue contorná-la.
"""
import json
import os
import re
import sys
from pathlib import Path

from fde import CLIENTES, cliente_ativo

# Entre o programa e o verbo pode haver opções, mas não outro comando.
MEIO = r"\b[^|;&\n]*?\s"
RISCO = [
    (r"\bgit" + MEIO + r"push\b", "envia código para um repositório remoto"),
    (r"\bgh\s+(pr|issue|release|repo|workflow)\s+(create|merge|close|comment|edit|delete|review|run)\b", "altera o GitHub"),
    (r"\bkubectl" + MEIO + r"(apply|create|delete|edit|patch|replace|scale|rollout|exec|drain|cordon|set)\b", "altera um cluster"),
    (r"\bhelm" + MEIO + r"(install|upgrade|uninstall|rollback)\b", "altera um cluster"),
    (r"\b(terraform|tofu)" + MEIO + r"(apply|destroy|import)\b", "altera infraestrutura"),
    (r"\b(fly|flyctl|vercel|gcloud|az|railway|heroku)" + MEIO + r"(deploy|delete|destroy|create|update|set|restart|scale)\b", "altera um ambiente"),
    (r"\b(npm|pnpm|yarn|docker|podman)" + MEIO + r"(publish|push)\b", "publica um artefato"),
    (r"\baws\s+s3\s+(rm|rb|cp|mv|sync|mb)\b", "altera dados no S3"),
    (r"\baws" + MEIO + r"(delete|put|create|update|terminate|stop|start|reboot|modify|invoke|run)(-[\w-]+)?\b", "altera recursos na AWS"),
    (r"\b(psql|mysql|sqlcmd|sqlite3|bq|clickhouse-client)\b[\s\S]*\b(drop|truncate|alter|delete\s+from|insert\s+into|update\s+\S+\s+set)\b", "escreve em um banco de dados"),
    (r"\b(ssh|scp|rsync)\s", "acessa outra máquina"),
    (r"\brm\s+(-\w+\s+)*-\w*[rR]", "apaga uma pasta inteira"),
    (r"\bfde(\.py)?\s+usar\b", "troca o cliente ativo; depois de trocar, comece uma conversa nova"),
]
CURL_ESCRITA = re.compile(r"\bcurl\b.*(-X\s*(POST|PUT|PATCH|DELETE)|--request[ =](POST|PUT|PATCH|DELETE)|\s-d\b|--data|--json|\s-F\b|\s-T\b)", re.S)
URL_LOCAL = re.compile(r"https?://(localhost|127\.0\.0\.1|0\.0\.0\.0)\b")
MCP_LE = {"get", "list", "read", "search", "query", "fetch", "find", "describe", "lookup"}
MCP_ESCREVE = {"send", "create", "update", "delete", "remove", "add", "edit", "post", "reply", "publish",
               "transition", "write", "upload", "deploy", "merge", "restart", "stop", "start", "suspend",
               "schedule", "invite", "share", "move", "archive", "set", "comment"}


def responder(decisao, motivo):
    print(json.dumps({"hookSpecificOutput": {
        "hookEventName": "PreToolUse",
        "permissionDecision": decisao,
        "permissionDecisionReason": motivo,
    }}, ensure_ascii=False))
    sys.exit(0)


def cliente_do_caminho(texto, cwd):
    """Slug do cliente apontado, '*' para a pasta de todos, None se for fora dela."""
    real = os.path.realpath(os.path.join(cwd, os.path.expanduser(texto)))
    try:
        partes = Path(real).relative_to(os.path.realpath(CLIENTES)).parts
    except ValueError:
        return None
    if not partes or re.search(r"[*?\[{]", partes[0]):
        return "*"
    return partes[0]


def caminhos(ferramenta, entrada):
    if ferramenta == "Bash":
        palavras = re.split(r"[\s'\"`=;|&<>()]+", entrada.get("command", ""))
        return [p for p in palavras if "/" in p or p in ("clientes", "..")]
    achados = [entrada[k] for k in ("file_path", "path", "notebook_path") if entrada.get(k)]
    if ferramenta == "Glob" and entrada.get("pattern"):
        achados.append(os.path.join(entrada.get("path") or "", entrada["pattern"]))
    return achados


def checar_isolamento(ferramenta, entrada, cwd):
    ativo = cliente_ativo()
    for c in caminhos(ferramenta, entrada):
        alvo = cliente_do_caminho(c, cwd)
        if alvo == "*":
            responder("deny", "Não acesse a pasta de todos os clientes. Para uma visão geral, use: ./fde lista")
        if alvo and alvo != ativo:
            responder("deny", f"O cliente ativo é '{ativo or 'nenhum'}' e isto acessa '{alvo}'. "
                              "Não contorne: avise a pessoa, que decide se quer trocar de cliente.")


def checar_risco(ferramenta, entrada):
    if ferramenta == "Bash":
        comando = entrada.get("command", "")
        for padrao, motivo in RISCO:
            if re.search(padrao, comando, re.I):
                responder("ask", f"fdetools: este comando {motivo}.")
        if CURL_ESCRITA.search(comando) and not URL_LOCAL.search(comando):
            responder("ask", "fdetools: este comando envia dados para um serviço externo.")
    elif ferramenta.startswith("mcp__"):
        nome = re.sub(r"([a-z])([A-Z])", r"\1_\2", ferramenta.split("__")[-1]).lower()
        palavras = set(re.split(r"[_-]+", nome))
        if palavras & MCP_ESCREVE and not palavras & MCP_LE:
            responder("ask", "fdetools: esta ferramenta altera um sistema externo.")


if __name__ == "__main__":
    try:
        evento = json.load(sys.stdin)
        ferramenta, entrada = evento["tool_name"], evento.get("tool_input") or {}
        checar_isolamento(ferramenta, entrada, evento.get("cwd") or os.getcwd())
        checar_risco(ferramenta, entrada)
    except Exception as e:  # trava quebrada bloqueia, em vez de liberar em silêncio
        print(f"Trava do fdetools falhou ({e!r}); ação bloqueada.", file=sys.stderr)
        sys.exit(2)
