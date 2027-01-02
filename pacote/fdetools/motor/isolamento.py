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
from nucleo import RAIZ, tr

SAIDA_MAXIMA = 8000
ESGOTADO = 124
CREDENCIAIS = [".ssh", ".aws", ".gnupg", ".azure", ".kube", ".netrc", ".git-credentials", ".config/gcloud",
               ".config/gh", ".docker/config.json", ".pgpass", ".my.cnf", ".claude", ".claude.json", "Library/Keychains"]
# Registros privados de pacotes: só o comando de preparar, que a pessoa aprova, pode lê-las.
DE_PACOTES = [".npmrc", ".pypirc"]
RESOLV = Path("/etc/resolv.conf")
SEGREDO = re.compile(r"^\.env(\..+)?$|\.(pem|key|p12|pfx)$", re.I)
EXEMPLO = re.compile(r"\.(example|sample|template|dist)$", re.I)
VARIAVEL_SECRETA = re.compile(r"TOKEN|SECRET|PASSW|SENHA|CREDENTIAL|PRIVATE|KEY$|_(PAT|AUTH|DSN)$|^(AWS|ANTHROPIC|CLAUDE|SSH)_", re.I)
URL_COM_SENHA = re.compile(r"://[^/\s:@]*:[^/\s@]+@")
NAO_VISITAR = {".git", ".fdetools", "node_modules", ".venv", "venv", "__pycache__"}


def disponivel():
    """Vazio se dá para isolar; senão, o que falta."""
    if sys.platform == "darwin":
        if not shutil.which("sandbox-exec"):
            return tr("O sandbox-exec do macOS não foi encontrado.")
        return _experimentar(["sandbox-exec", "-p", "(version 1)(allow default)", "true"])
    if sys.platform.startswith("linux"):
        falta = [p for p in ("bwrap", "socat") if not shutil.which(p)]  # socat: exigido pelo Claude Code
        if falta:
            return tr("Instale o que falta para isolar os comandos: {x}", x=', '.join(falta))
        return _experimentar(["bwrap", "--ro-bind", "/", "/", "--dev", "/dev", "--proc", "/proc", "--tmpfs", "/run",
                              "--unshare-pid", "--unshare-net", "true"])
    return tr("Este sistema não tem isolamento de comandos.")


def _experimentar(comando):
    """Estar instalado não basta: o sistema, um contêiner ou outro isolamento por fora podem recusar."""
    try:
        r = subprocess.run(comando, stdin=subprocess.DEVNULL, capture_output=True, text=True, errors="replace", timeout=20)
    except (OSError, subprocess.TimeoutExpired) as e:
        return tr("O isolamento de comandos não funciona aqui: {e}", e=e)
    e = r.stderr.strip()[-300:]
    return tr("O isolamento de comandos não funciona aqui: {e}", e=e) if r.returncode else ""


def sem_segredos(manter=()):
    """O ambiente da pessoa sem o que parece credencial, salvo os prefixos em `manter`."""
    def serve(nome, valor):
        if nome.startswith(tuple(manter)) or nome.upper().endswith("_PROXY"):  # sem o proxy não haveria rede
            return True
        return not VARIAVEL_SECRETA.search(nome) and not URL_COM_SENHA.search(valor)
    return {k: v for k, v in os.environ.items() if serve(k, v)}


def segredos(preparar=False):
    """Credenciais da pessoa e arquivos de segredo do projeto que existem agora."""
    achados = [Path.home() / c for c in CREDENCIAIS + ([] if preparar else DE_PACOTES)]
    for pasta, pastas, arquivos in os.walk(RAIZ):
        pastas[:] = [p for p in pastas if p not in NAO_VISITAR]
        achados += [Path(pasta) / a for a in arquivos if SEGREDO.search(a) and not EXEMPLO.search(a)]
    return [Path(os.path.realpath(p)) for p in achados if p.exists()]


def marca(arvore):
    """Identifica, na lista de processos, os comandos desta cópia."""
    return f"fdetools-comando[{os.path.realpath(arvore)}]"


def rodar(comando, arvore, temporaria, timeout, rede=False):
    """Devolve (código de saída, fim da saída). Tempo esgotado devolve 124."""
    arvore, temporaria = Path(os.path.realpath(arvore)), Path(os.path.realpath(temporaria))
    cache = temporaria / "cache"
    ambiente = sem_segredos()
    ambiente.update(TMPDIR=str(temporaria), XDG_CACHE_HOME=str(cache), PIP_CACHE_DIR=str(cache / "pip"),
                    npm_config_cache=str(cache / "npm"), GOMODCACHE=str(cache / "gomod"), GOCACHE=str(cache / "go"),
                    CARGO_HOME=str(cache / "cargo"), PYTHONDONTWRITEBYTECODE="1", CI="1")
    montar = _macos if sys.platform == "darwin" else _linux
    try:
        # O exit no fim mantém vivo o sh que leva a marca, em vez de ele virar o último comando.
        codigo, saida, _ = agente.rodar_processo(
            [*montar(arvore, temporaria, rede), "sh", "-c", f"{comando}\nexit $?", marca(arvore)],
            "", arvore, ambiente, timeout, juntar=True)
    except subprocess.TimeoutExpired as e:
        minutos = timeout / 60
        return ESGOTADO, e.output[-SAIDA_MAXIMA:] + tr("\nO comando passou do limite de {minutos:g} minutos: {comando}", minutos=minutos, comando=comando)
    except agente.SaidaDemais as e:
        return ESGOTADO, str(e)[-SAIDA_MAXIMA:] + tr("\nInterrompi o comando porque a saída passou do limite: {comando}", comando=comando)
    return codigo, saida[-SAIDA_MAXIMA:]


def _macos(arvore, temporaria, rede):
    def alvo(tipo, p):
        texto = str(p).replace("\\", "\\\\").replace('"', '\\"')
        return f'({tipo} "{texto}")'

    # Pedir a outro programa que faça o serviço seria uma saída: o processo aberto não herda estas regras.
    regras = ["(version 1)", "(allow default)", "(deny lsopen)", "(deny job-creation)", "(deny appleevent-send)",
              '(deny mach-lookup (global-name "com.apple.SecurityServer") (global-name "com.apple.securityd.xpc"))']
    if not rede:
        regras += ["(deny network*)", '(allow network-bind (local ip "*:*"))',
                   '(allow network-inbound (local ip "localhost:*"))',
                   '(allow network-outbound (remote ip "localhost:*"))']
    regras += ["(deny file-write*)",
               f"(allow file-write* {alvo('subpath', arvore)} {alvo('subpath', temporaria)}"
               ' (literal "/dev/null") (literal "/dev/tty") (subpath "/dev/fd"))',
               f"(deny file-write* {alvo('literal', arvore / '.git')} {alvo('subpath', arvore / '.claude')})"]
    proibidos = " ".join(alvo("subpath", s) for s in segredos(preparar=rede))
    if proibidos:
        regras.append(f"(deny file-read* {proibidos})")
    return ["sandbox-exec", "-p", "\n".join(regras)]


def _linux(arvore, temporaria, rede):
    c = ["bwrap", "--ro-bind", "/", "/", "--dev", "/dev", "--proc", "/proc", "--tmpfs", "/run",
         "--unshare-pid", "--die-with-parent"]
    for s in segredos(preparar=rede):  # antes das áreas graváveis, que podem ficar dentro da home
        c += ["--tmpfs", str(s)] if s.is_dir() else ["--ro-bind", "/dev/null", str(s)]
    c += ["--bind", str(arvore), str(arvore), "--bind", str(temporaria), str(temporaria)]
    for protegido in (arvore / ".git", arvore / ".claude"):
        if protegido.exists():
            c += ["--ro-bind", str(protegido), str(protegido)]
    if not rede:
        c.append("--unshare-net")
    elif RESOLV.exists():  # costuma ser um atalho para dentro do /run, que escondemos
        c += ["--ro-bind", os.path.realpath(RESOLV), os.path.realpath(RESOLV)]
    return [*c, "--chdir", str(arvore), "--"]
