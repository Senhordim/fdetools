"""Acha segredos e dados pessoais em textos, sem nunca mostrar o valor.

Só reconhece formatos conhecidos: não achar nada não prova que não há nada.
As repetições têm limite para que uma linha enorme não trave a busca.
"""
import re
from collections import Counter
from dataclasses import dataclass, field

from nucleo import IDIOMA, tr


@dataclass(frozen=True)
class Achado:
    tipo: str
    grupo: str  # segredo, pessoal ou contato
    marcador: str
    linha: int
    inicio: int
    fim: int
    valor: str = field(repr=False)


def _variado(valor):
    """Uma chave de verdade tem muitos caracteres diferentes; xxxxxxxx é exemplo."""
    return len(set(valor)) >= 10 and not valor.endswith("EXAMPLE")


def _openai(valor):
    return _variado(valor) and all(re.search(c, valor) for c in ("[a-z]", "[A-Z]", "[0-9]"))


def _privada(valor):
    return re.search(r"[A-Za-z0-9+/=]{40}", valor)


FICTICIAS = re.compile(
    r"(?:(?:my|your|minha|sua|some|example|exemplo)[_-]?)?(?:secret[_-]?)?(?:senha|password|passwd|pass|pwd|secret|segredo)|"
    r"changeme|example|exemplo|redacted|removed|removida|masked|hidden|filtered", re.I)
VARIAVEL = re.compile(r"[$#]?\{.*\}|\$\(.*\)|\$[A-Z_][A-Z0-9_]*|\$[A-Za-z_]+|%[a-z]|%\(\w+\)s|%[A-Za-z_]+%|\*+|x+|\.+|\[.*\]")
COMUNS = {"postgres", "root", "admin", "mysql", "redis", "guest", "dev", "test", "teste"}


def _senha(m):
    usuario, senha, servidor = m.group("usuario"), m.group("valor"), m.group("servidor")
    if FICTICIAS.fullmatch(senha) or VARIAVEL.fullmatch(senha):
        return False
    if servidor in ("localhost", "0.0.0.0", "host.docker.internal") or servidor.startswith("127."):
        return False  # só funciona na máquina de quem desenvolve
    return "." in servidor or senha not in COMUNS | {usuario}


def _digitos(valor):
    return re.sub(r"\D", "", valor)


def _cpf(valor):
    n = [int(d) for d in _digitos(valor)]
    return len(set(n)) > 1 and all(
        sum(d * p for d, p in zip(n, range(t + 1, 1, -1))) * 10 % 11 % 10 == n[t] for t in (9, 10))


def _cartao(valor):
    n = [int(d) for d in reversed(_digitos(valor))]
    return len(set(n)) > 1 and sum(n[::2] + [sum(divmod(2 * d, 10)) for d in n[1::2]]) % 10 == 0


def _regra(tipo, grupo, marcador, regex, valida, opcoes=0):
    return tipo, grupo, marcador, re.compile(regex, opcoes), valida


def _no_valor(f):
    return lambda m: f(m.group("valor"))


# Em logs, o valor pode vir colado em uma quebra escapada (\n), em um código de cor (\x1b[31m) ou de URL (%3D).
COLADO = r"(?<=\\[nrtbf])|(?<=[\[;\d]\dm)|(?<=\[m)|(?<=%[0-9A-Fa-f]{2})"
INICIO = rf"(?:(?<![\w.+\\-])|(?<=\\)(?![nrtbf])|{COLADO})"
FIM_PEM = r"-----END (?:[A-Z]{1,12} ){0,2}PRIVATE KEY(?: BLOCK)?-----"
CARTAO = (r"(?P<valor>(?:[2-6]\d{3}(?P<s>SEP)\d{4}(?P=s)\d{4}(?P=s)\d{4}|3[47]\d\d(?P<t>SEP)\d{6}(?P=t)\d{5}))"
          r"(?![A-Za-z0-9_-]|\.\d|[ -]\d{4}(?!\d))")

REGRAS = [
    _regra("chave privada", "segredo", "CHAVE",
           r"(?P<valor>-----BEGIN (?:[A-Z]{1,12} ){0,2}PRIVATE KEY(?: BLOCK)?-----"
           rf"(?:(?:(?!-----BEGIN )[\s\S]){{1,20000}}?{FIM_PEM}|(?:(?:\s|\\[nr]){{1,4}}[A-Za-z0-9+/=]{{20,5000}}){{1,400}}))",
           _no_valor(_privada)),
    _regra("chave da AWS", "segredo", "CHAVE", r"(?:(?<![A-Z0-9])|(?<=%[0-9A-F]{2}))(?P<valor>A(?:KI|SI)A[A-Z0-9]{16})(?![A-Za-z0-9])", _no_valor(_variado)),
    _regra("chave da AWS", "segredo", "CHAVE",
           r"(?:secret[_ -]?access|aws[_ -]?secret)[_ -]?key[\"'\\]{0,3}\s{0,5}[=:]\s{0,5}[\"'\\]{0,3}(?P<valor>[A-Za-z0-9/+]{40})(?![A-Za-z0-9/+=])",
           lambda m: _variado(m.group("valor")) and not m.group("valor").endswith("EXAMPLEKEY"), re.I),
    _regra("chave do GitHub", "segredo", "CHAVE", r"(?P<valor>gh[pousr]_[A-Za-z0-9]{36,255}|github_pat_\w{60,255})", _no_valor(_variado)),
    _regra("chave da Anthropic", "segredo", "CHAVE", r"(?P<valor>sk-ant-[\w-]{20,255})", _no_valor(_variado)),
    _regra("chave da OpenAI", "segredo", "CHAVE",  # começa pelo texto fixo, que é rápido de achar, e só depois olha para trás
           r"(?P<valor>sk-(?:(?<![\w.+\\-]sk-)|(?<=\\[nrtbf]sk-)|(?<=[\[;\d]\dmsk-)|(?<=\[msk-)|(?<=%[0-9A-Fa-f]{2}sk-))(?!ant-)[\w-]{32,255})", _no_valor(_openai)),
    _regra("chave do Google", "segredo", "CHAVE", r"(?P<valor>AIza[\w-]{35})(?![\w-])", _no_valor(_variado)),
    _regra("chave do Slack", "segredo", "CHAVE",
           r"(?P<valor>(?:xox[abeoprs]|xapp)-[A-Za-z0-9-]{20,255}|https://hooks\.slack\.com/services/T\w{6,20}/B\w{6,20}/\w{20,40})",
           _no_valor(_variado)),
    # A senha vai até o último @ antes do servidor. Só número seguido de / ? , é a porta, e não uma senha.
    _regra("senha em URL", "segredo", "SENHA",
           r"://(?P<usuario>[^\s:/@\"'<>\\]{0,100}):(?!\d{1,5}[/?#,;&)\]|])"
           r"(?P<valor>[^\s/?\"'<>\\]{1,200}|[^\s@\"'<>\\]{1,200})@(?P<servidor>[A-Za-z0-9_.-]{1,255})",
           _senha),
    _regra("CPF", "pessoal", "CPF", r"(?<!\d)(?<!\d\.)(?P<valor>\d{3}\.\d{3}\.\d{3}-\d{2})(?!\d)", _no_valor(_cpf)),
    _regra("CPF", "pessoal", "CPF", r"cpf[^\d\n]{0,20}(?P<valor>\d{3}\.?\d{3}\.?\d{3}-?\d{2})(?!\d)", _no_valor(_cpf), re.I),
    # Um número de 16 dígitos passa na conta do cartão em 10% dos casos: junto, só conta com a palavra por perto.
    _regra("cartão", "pessoal", "CARTAO", rf"(?:(?<![A-Za-z0-9_.-])|{COLADO})(?<!\d{{4}}[ -])" + CARTAO.replace("SEP", "[ -]"), _no_valor(_cartao)),
    _regra("cartão", "pessoal", "CARTAO", r"(?:cart[aã]o|card)[^\d\n]{0,20}" + CARTAO.replace("SEP", "[ -]?"), _no_valor(_cartao), re.I),
]
ARQUIVOS = re.compile(r"\.(?:png|jpe?g|gif|svg|webp|ico|css|js|ts|json|html?)$", re.I)
EMAIL = _regra("e-mail", "contato", "EMAIL", INICIO + r"(?P<valor>[\w.+-]{1,64}@(?:[\w-]{1,63}\.){1,5}[A-Za-z]{2,24})(?![\w-])",
               lambda m: not ARQUIVOS.search(m.group("valor")))  # logo@2x.png
# O nome em português é o que fica gravado; o inglês só aparece no texto. Os dois são reconhecidos em qualquer projeto.
EM_INGLES = {"CARTAO": "CARD", "CHAVE": "KEY", "SENHA": "PASSWORD"}
DO_INGLES = {en: pt for pt, en in EM_INGLES.items()}
MARCADOR = re.compile(r"\[(CPF|EMAIL|CARTAO|CHAVE|SENHA|CARD|KEY|PASSWORD)-(\d{1,6})\]")


def achar(texto, emails=False):
    """Os achados, na ordem do texto e sem sobreposição."""
    brutos = []
    for ordem, (tipo, grupo, marcador, regex, valida) in enumerate(REGRAS + [EMAIL] * emails):
        for m in regex.finditer(texto):
            if valida(m):
                valor = m.group("valor")
                brutos.append((*m.span("valor"), ordem, tipo, grupo, marcador, _digitos(valor) if grupo == "pessoal" else valor))
    achados, linha, visto, fim_anterior = [], 1, 0, 0
    for inicio, fim, _, tipo, grupo, marcador, valor in sorted(brutos, key=lambda b: b[:3]):
        if inicio < fim_anterior:
            continue
        linha += texto.count("\n", visto, inicio)
        visto, fim_anterior = inicio, fim
        achados.append(Achado(tipo, grupo, marcador, linha, inicio, fim, valor))
    return achados


def mascarar(textos, usados=None, emails=True):
    """Troca os valores por marcadores. O mesmo valor recebe o mesmo marcador em todos os textos.

    `usados` guarda o último número de cada marcador. Ele e os marcadores que já estão nos textos
    evitam que duas pessoas recebam o mesmo [CPF-1].
    """
    usados = {} if usados is None else usados
    for texto in textos:
        for marcador, n in MARCADOR.findall(texto):
            marcador = DO_INGLES.get(marcador, marcador)
            usados[marcador] = max(usados.get(marcador, 0), int(n))
    por_texto = [achar(t, emails) for t in textos]
    marcas, contagem = {}, Counter()
    for a in (a for achados in por_texto for a in achados):
        if (a.marcador, a.valor) not in marcas:
            usados[a.marcador] = usados.get(a.marcador, 0) + 1
            nome = EM_INGLES.get(a.marcador, a.marcador) if IDIOMA == "en" else a.marcador
            marcas[a.marcador, a.valor] = a, f"[{nome}-{usados[a.marcador]}]"
    # O mesmo valor pode aparecer de novo sem o contexto que o denunciou. Senha que é só uma palavra fica: estragaria o texto.
    conhecidos = {v: par for (m, v), par in marcas.items()
                  if m == "CPF" or (m == "CHAVE" and len(v) == 40) or (m == "SENHA" and len(v) >= 8 and not v.isalpha())}
    senhas = [rf"(?<!\w){re.escape(v)}(?!\w)" for v, (a, _) in conhecidos.items() if a.marcador == "SENHA"]
    soltos = re.compile("|".join([r"(?<!\d)\d{11}(?!\d)", r"(?<![A-Za-z0-9/+])[A-Za-z0-9/+]{40}(?![A-Za-z0-9/+=])", *senhas]))

    def trocar(trecho):
        def troca(m):
            if m.group() not in conhecidos:
                return m.group()
            achado, marca = conhecidos[m.group()]
            contagem[achado.tipo] += 1
            return marca
        return soltos.sub(troca, trecho)

    prontos = []
    for texto, achados in zip(textos, por_texto):
        partes, fim = [], 0
        for a in achados:
            partes += [trocar(texto[fim:a.inicio]), marcas[a.marcador, a.valor][1]]
            contagem[a.tipo] += 1
            fim = a.fim
        prontos.append("".join(partes + [trocar(texto[fim:])]))
    return prontos, dict(contagem)


def limpar(texto):
    """Para o que o motor repete em mensagens, estado e commits. E-mails ficam."""
    return mascarar([texto], emails=False)[0][0]


def abrir(dados):
    """(texto, codificação) se os bytes forem texto, ou None. Codificar de volta devolve os mesmos bytes."""
    if dados.startswith((b"%PDF", b"PK\x03\x04", b"\x1f\x8b")):
        return None
    codificacoes = ["utf-16"] if dados.startswith((b"\xff\xfe", b"\xfe\xff")) else [] if b"\0" in dados else ["utf-8-sig", "utf-8", "latin-1"]
    for cod in codificacoes:
        try:
            texto = dados.decode(cod)
        except UnicodeDecodeError:
            continue
        if texto.encode(cod) == dados:
            return texto, cod
    return None


def descrever(onde, achados):
    """Uma linha por tipo: onde está e o que é, nunca o valor."""
    por_tipo = {}
    for a in achados:
        linhas = por_tipo.setdefault(a.tipo, [])
        if a.linha not in linhas[-1:]:
            linhas.append(a.linha)
    return [f"{onde}, {_linhas(linhas)}: {tr(tipo)}" for tipo, linhas in por_tipo.items()]


def _linhas(n):
    if len(n) == 1:
        unica = n[0]
        return tr("linha {unica}", unica=unica)
    primeira, segunda, *resto = n
    return tr("linhas {primeira}, {segunda} e mais {len}", primeira=primeira, segunda=segunda, len=len(resto)) if resto else tr("linhas {primeira} e {segunda}", primeira=primeira, segunda=segunda)
