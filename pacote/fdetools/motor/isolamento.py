"""Roda comandos sem rede, sem segredos e com escrita só na área da execução.

Os testes executam código que um agente escreveu; por isso não rodam soltos.
"""
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

import agente
from nucleo import RAIZ

SAIDA_MAXIMA = 8000
ESGOTADO = 124
CREDENCIAIS = [".ssh", ".aws", ".gnupg", ".azure", ".kube", ".netrc", ".git-credentials", ".config/gcloud",
               ".config/gh", ".docker/config.json", ".claude", ".claude.json", "Library/Keychains"]
SEGREDO = re.compile(r"^\.env(\..+)?$|\.(pem|key|p12|pfx)$", re.I)
EXEMPLO = re.compile(r"\.(example|sample|template|dist)$", re.I)
VARIAVEL_SECRETA = re.compile(r"TOKEN|SECRET|PASSW|SENHA|CREDENTIAL|API_?KEY|PRIVATE|^(AWS|ANTHROPIC|CLAUDE|SSH)_", re.I)
NAO_VISITAR = {".git", ".fdetools", "node_modules", ".venv", "venv", "__pycache__"}


def disponivel():
    """Vazio se dá para isolar; senão, o que falta."""
    if sys.platform == "darwin":
        return "" if shutil.which("sandbox-exec") else "O sandbox-exec do macOS não foi encontrado."
    if sys.platform.startswith("linux"):
        falta = [p for p in ("bwrap", "socat") if not shutil.which(p)]  # socat: exigido pelo Claude Code
        return f"Instale o que falta para isolar os comandos: {', '.join(falta)}" if falta else ""
    return "Este sistema não tem isolamento de comandos."


def segredos():
    """Credenciais da pessoa e arquivos de segredo do projeto que existem agora."""
    achados = [Path.home() / c for c in CREDENCIAIS]
    for pasta, pastas, arquivos in os.walk(RAIZ):
        pastas[:] = [p for p in pastas if p not in NAO_VISITAR]
        achados += [Path(pasta) / a for a in arquivos if SEGREDO.search(a) and not EXEMPLO.search(a)]
    return [Path(os.path.realpath(p)) for p in achados if p.exists()]


def rodar(comando, arvore, temporaria, timeout, rede=False):
    """Devolve (código de saída, fim da saída). Tempo esgotado devolve 124."""
    arvore, temporaria = Path(os.path.realpath(arvore)), Path(os.path.realpath(temporaria))
    cache = temporaria / "cache"
    ambiente = {k: v for k, v in os.environ.items() if not VARIAVEL_SECRETA.search(k)}
    ambiente.update(TMPDIR=str(temporaria), XDG_CACHE_HOME=str(cache), PIP_CACHE_DIR=str(cache / "pip"),
                    npm_config_cache=str(cache / "npm"), GOMODCACHE=str(cache / "gomod"), GOCACHE=str(cache / "go"),
                    CARGO_HOME=str(cache / "cargo"), PYTHONDONTWRITEBYTECODE="1", CI="1")
    montar = _macos if sys.platform == "darwin" else _linux
    try:
        codigo, saida, erros = agente.rodar_processo(
            [*montar(arvore, temporaria, rede), "sh", "-c", comando], "", arvore, ambiente, timeout)
    except subprocess.TimeoutExpired:
        return ESGOTADO, f"O comando passou do limite de {timeout / 60:g} minutos: {comando}"
    return codigo, (saida + erros)[-SAIDA_MAXIMA:]


def _macos(arvore, temporaria, rede):
    def alvo(tipo, p):
        texto = str(p).replace("\\", "\\\\").replace('"', '\\"')
        return f'({tipo} "{texto}")'

    regras = ["(version 1)", "(allow default)"]
    if not rede:
        regras += ["(deny network*)", '(allow network-bind (local ip "*:*"))',
                   '(allow network-inbound (local ip "localhost:*"))',
                   '(allow network-outbound (remote ip "localhost:*"))']
    regras += ["(deny file-write*)",
               f"(allow file-write* {alvo('subpath', arvore)} {alvo('subpath', temporaria)}"
               ' (literal "/dev/null") (literal "/dev/tty") (subpath "/dev/fd"))',
               f"(deny file-write* {alvo('literal', arvore / '.git')} {alvo('subpath', arvore / '.claude')})"]
    proibidos = " ".join(alvo("subpath", s) for s in segredos())
    if proibidos:
        regras.append(f"(deny file-read* {proibidos})")
    return ["sandbox-exec", "-p", "\n".join(regras)]


def _linux(arvore, temporaria, rede):
    c = ["bwrap", "--ro-bind", "/", "/", "--dev", "/dev", "--proc", "/proc", "--tmpfs", "/run",
         "--unshare-pid", "--die-with-parent"]
    for s in segredos():  # antes das áreas graváveis, que podem ficar dentro da home
        c += ["--tmpfs", str(s)] if s.is_dir() else ["--ro-bind", "/dev/null", str(s)]
    c += ["--bind", str(arvore), str(arvore), "--bind", str(temporaria), str(temporaria)]
    for protegido in (arvore / ".git", arvore / ".claude"):
        if protegido.exists():
            c += ["--ro-bind", str(protegido), str(protegido)]
    if not rede:
        c.append("--unshare-net")
    return [*c, "--chdir", str(arvore), "--"]
