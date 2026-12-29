#!/usr/bin/env python3
"""Hook PreToolUse: pede confirmação para ações com efeito externo.

É uma trava contra engano, não um sandbox: um comando montado de propósito
(variáveis, scripts) consegue contorná-la.
"""
import json
import re
import sys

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
        checar_risco(ferramenta, entrada)
    except Exception as e:  # trava quebrada bloqueia, em vez de liberar em silêncio
        print(f"Trava do fdetools falhou ({e!r}); ação bloqueada.", file=sys.stderr)
        sys.exit(2)
