"""Acha segredos e dados pessoais em textos, sem nunca mostrar o valor.

Só reconhece formatos conhecidos: não achar nada não prova que não há nada.
As repetições têm limite para que uma linha enorme não trave a busca.
"""
import re
from collections import Counter
from dataclasses import dataclass, field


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


FICTICIAS = {"senha", "password", "passwd", "pass", "pwd", "secret", "changeme", "example", "exemplo"}
VARIAVEL = re.compile(r"\$\{.*\}|\$\(.*\)|\$[A-Z_][A-Z0-9_]*|\$[a-z_]+|\{.*\}|%s|%\(\w+\)s|\*+|x+|\.+|\[.*\]")


def _senha(m):
    usuario, senha, servidor = m.group("usuario"), m.group("valor"), m.group("servidor")
    local = "." not in servidor or servidor.startswith("127.")
    return not (senha.lower() in FICTICIAS or VARIAVEL.fullmatch(senha) or (senha == usuario and local))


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


REGRAS = [
    _regra("chave privada", "segredo", "CHAVE",
           r"(?P<valor>-----BEGIN (?:[A-Z]{1,12} ){0,2}PRIVATE KEY(?: BLOCK)?-----"
           r"(?:(?:(?!-----BEGIN )[\s\S]){1,20000}?-----END (?:[A-Z]{1,12} ){0,2}PRIVATE KEY(?: BLOCK)?-----|[A-Za-z0-9+/=\s\\]{1,20000}))",
           _no_valor(_privada)),
    _regra("chave da AWS", "segredo", "CHAVE", r"(?<![A-Za-z0-9])(?P<valor>A(?:KI|SI)A[A-Z0-9]{16})(?![A-Za-z0-9])", _no_valor(_variado)),
    _regra("chave da AWS", "segredo", "CHAVE",
           r"secret_?access_?key[\"'\\]{0,3}\s{0,5}[=:]\s{0,5}[\"'\\]{0,3}(?P<valor>[A-Za-z0-9/+]{40})(?![A-Za-z0-9/+=])",
           lambda m: _variado(m.group("valor")) and not m.group("valor").endswith("EXAMPLEKEY"), re.I),
    _regra("chave do GitHub", "segredo", "CHAVE", r"(?<![A-Za-z0-9])(?P<valor>gh[pousr]_[A-Za-z0-9]{36,255}|github_pat_\w{60,255})", _no_valor(_variado)),
    _regra("chave da Anthropic", "segredo", "CHAVE", r"(?<![A-Za-z0-9])(?P<valor>sk-ant-[\w-]{20,255})", _no_valor(_variado)),
    _regra("chave da OpenAI", "segredo", "CHAVE", r"(?<![A-Za-z0-9-])(?P<valor>sk-(?!ant-)[\w-]{32,255})", _no_valor(_openai)),
    _regra("chave do Google", "segredo", "CHAVE", r"(?<![A-Za-z0-9])(?P<valor>AIza[\w-]{35})(?![\w-])", _no_valor(_variado)),
    _regra("chave do Slack", "segredo", "CHAVE",
           r"(?<![A-Za-z0-9])(?P<valor>xox[abeoprs]-[A-Za-z0-9-]{20,255}|https://hooks\.slack\.com/services/T\w{6,20}/B\w{6,20}/\w{20,40})",
           _no_valor(_variado)),
    _regra("senha em URL", "segredo", "SENHA",
           r"(?<![A-Za-z0-9+.-])[A-Za-z][A-Za-z0-9+.-]{1,20}://(?P<usuario>[^\s:/@\"'<>]{0,100}):(?P<valor>[^\s/@\"'<>]{1,200})@(?P<servidor>[\w.-]{1,255})",
           _senha),
    _regra("CPF", "pessoal", "CPF", r"(?<!\d)(?<!\d[.-])(?P<valor>\d{3}\.\d{3}\.\d{3}-\d{2})(?!\d)", _no_valor(_cpf)),
    _regra("CPF", "pessoal", "CPF", r"cpf[^\d\n]{0,20}(?P<valor>\d{3}\.?\d{3}\.?\d{3}-?\d{2})(?!\d)", _no_valor(_cpf), re.I),
    _regra("cartão", "pessoal", "CARTAO",
           r"(?<![\w.-])(?P<valor>[2-6]\d{3}(?P<s>[ -]?)\d{4}(?P=s)\d{4}(?P=s)\d{4}|3[47]\d\d(?P<t>[ -]?)\d{6}(?P=t)\d{5})(?![\w-]|\.\d)",
           _no_valor(_cartao)),
]
EMAIL = _regra("e-mail", "contato", "EMAIL", r"(?<![\w.+-])(?P<valor>[\w.+-]{1,64}@[\w-]{1,63}(?:\.[\w-]{1,63}){1,5})", lambda m: True)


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


def mascarar(textos, usados=None):
    """Troca os valores por marcadores. O mesmo valor recebe o mesmo marcador em todos os textos.

    `usados` guarda o último número de cada marcador: quem o repassa não dá a duas pessoas o mesmo [CPF-1].
    """
    usados = {} if usados is None else usados
    por_texto = [achar(t, emails=True) for t in textos]
    marcas, contagem = {}, Counter()
    for a in (a for achados in por_texto for a in achados):
        if (a.marcador, a.valor) not in marcas:
            usados[a.marcador] = usados.get(a.marcador, 0) + 1
            marcas[a.marcador, a.valor] = a, f"[{a.marcador}-{usados[a.marcador]}]"
    # O mesmo valor pode aparecer de novo sem o contexto que o denunciou.
    conhecidos = {v: par for (m, v), par in marcas.items() if m in ("CPF", "CHAVE", "SENHA") and len(v) >= 8}
    soltos = re.compile("|".join([r"(?<!\d)\d{11}(?!\d)"] + [re.escape(v) for v in sorted(conhecidos, key=len, reverse=True) if not v.isdigit()]))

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
    return [f"{onde}, {_linhas(linhas)}: {tipo}" for tipo, linhas in por_tipo.items()]


def _linhas(n):
    if len(n) == 1:
        return f"linha {n[0]}"
    return f"linhas {n[0]} e {n[1]}" if len(n) == 2 else f"linhas {n[0]}, {n[1]} e mais {len(n) - 2}"
