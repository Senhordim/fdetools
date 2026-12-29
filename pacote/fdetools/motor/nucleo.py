"""O que os outros módulos compartilham: caminhos do projeto, erros e datas."""
import os
import re
import shutil
from datetime import datetime
from pathlib import Path

BASE = Path(__file__).resolve().parent.parent  # .fdetools/
RAIZ = BASE.parent                             # o projeto
REGISTROS = BASE / "registros"
EXECUCOES = BASE / "execucoes"
SQUADS = BASE / "squads"
AGENTES = RAIZ / ".claude" / "agents"

NAO_E_CODIGO = {".fdetools", ".claude", ".git", ".gitignore", ".gitattributes", ".DS_Store"}


class Erro(Exception):
    """Erro de uso: vira uma mensagem para a pessoa, sem traceback."""


def limpar(texto):
    """Uma linha só e sem '|', que separa os campos de acoes.md."""
    return " ".join((texto or "").replace("|", "/").split())


def validar_data(texto):
    try:
        if not re.fullmatch(r"\d{4}-\d{2}-\d{2}", texto):
            raise ValueError
        return datetime.strptime(texto, "%Y-%m-%d").date()
    except ValueError:
        raise Erro(f"Data inválida: '{texto}'. Use AAAA-MM-DD.") from None


def garantir_registros():
    """Cria os registros que faltam, como em um clone de projeto compartilhado."""
    for modelo in (BASE / "modelos" / "registros").glob("*.md"):
        if not (REGISTROS / modelo.name).exists():
            REGISTROS.mkdir(exist_ok=True)
            shutil.copy(modelo, REGISTROS / modelo.name)


def tem_codigo():
    """O projeto tem algum arquivo além do fdetools, do Claude e do git?"""
    for _, pastas, arquivos in os.walk(RAIZ):
        pastas[:] = [p for p in pastas if p not in NAO_E_CODIGO]
        if any(a not in NAO_E_CODIGO for a in arquivos):
            return True
    return False
