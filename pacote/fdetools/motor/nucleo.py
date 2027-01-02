"""O que os outros módulos compartilham: caminhos do projeto, erros e datas."""
import json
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
FDE = ".fdetools/fde squad"


def _idioma():
    """O idioma do projeto. Sem essa informação, português: era o único até a versão 0.2.0."""
    try:
        return "en" if json.loads((BASE / "manifesto.json").read_text(encoding="utf-8"))["idioma"] == "en" else "pt-BR"
    except (OSError, ValueError, KeyError, TypeError):
        return "pt-BR"


def _catalogo():
    """Sem um arquivo correto, as mensagens saem em português: um erro aqui desligaria a trava da conversa."""
    if IDIOMA != "en":
        return {}
    try:
        partes = json.loads(Path(__file__).with_name("en.json").read_text(encoding="utf-8"))
        return {p: {k: v for k, v in partes[p].items() if isinstance(v, str)} for p in ("motor", "board")}
    except (OSError, ValueError, KeyError, TypeError, AttributeError):
        return {}


IDIOMA = _idioma()
CATALOGO = _catalogo()


def tr(texto, /, **campos):
    """O texto no idioma do projeto. O original é o português, aqui no código; en.json traz o inglês."""
    texto = CATALOGO.get("motor", {}).get(texto, texto)
    return texto.format(**campos) if campos else texto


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
        raise Erro(tr("Data inválida: '{texto}'. Use AAAA-MM-DD.", texto=texto)) from None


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
