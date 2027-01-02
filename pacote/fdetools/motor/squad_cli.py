"""Comandos .fdetools/fde squad ..."""
import math
import re
import signal
import sys
from collections import Counter

import construcao
import sensiveis
from definicao import ancestrais, carregar, passo
from execucao import TERMINADAS, Execucao, carimbo, ler_anexos
from motor import executar, reabrir
from nucleo import AGENTES, EXECUCOES, FDE, SQUADS, Erro, tem_codigo, tr


def avisar(texto):
    print(texto, flush=True)  # em segundo plano, a saída precisa aparecer na hora


def registrar(sub):
    grupo = sub.add_parser("squad", help=tr("roda squads de agentes")).add_subparsers(dest="sub", required=True)

    def comando(nome, func, ajuda, execucao=False):
        c = grupo.add_parser(nome, help=ajuda, allow_abbrev=False)  # a trava procura as opções pelo nome inteiro
        if execucao:
            c.add_argument("execucao", metavar="run-id", nargs="?", help=tr("id da execução; dispensável se só houver uma aberta"))
        c.set_defaults(func=func)
        return c

    def recebe_dados(c):
        escolha = c.add_mutually_exclusive_group()
        escolha.add_argument("--mask", dest="mascarar", action="store_true", help=tr("troca segredos e dados pessoais por marcadores"))
        escolha.add_argument("--accept-sensitive", dest="aceitar_sensiveis", action="store_true", help=tr("aceita os dados sensíveis como estão"))

    comando("list", cmd_lista, tr("squads disponíveis"))
    comando("validate", cmd_validar, tr("confere a definição de uma squad")).add_argument("squad")
    c = comando("run", cmd_rodar, tr("começa uma execução"))
    c.add_argument("squad")
    c.add_argument("entrada", metavar="request", help=tr("o pedido; use - para ler da entrada padrão"))
    c.add_argument("--attach", dest="anexo", metavar="FILE", action="append", default=[], help=tr("arquivo para os agentes lerem; pode repetir"))
    c.add_argument("--limit", dest="limite", metavar="USD", help=tr("limite de custo em dólares"))
    recebe_dados(c)
    comando("status", cmd_status, tr("passos, custo e próxima decisão"), True)
    c = comando("continue", cmd_continuar, tr("segue de onde parou"), True)
    c.add_argument("--limit", dest="limite", metavar="USD", help=tr("novo limite total, em dólares"))
    c.add_argument("--guidance", dest="orientacao", metavar="TEXT", help=tr("recado para o programador de uma construção"))
    recebe_dados(c)
    c = comando("approve", cmd_aprovar, tr("aprova o que está em espera"), True)
    c.add_argument("--answer", dest="resposta", metavar="TEXT", help=tr("resposta ao checkpoint"))
    c.add_argument("--attach", dest="anexo", metavar="FILE", action="append", default=[], help=tr("arquivo para os agentes lerem; pode repetir"))
    recebe_dados(c)
    c = comando("reject", cmd_rejeitar, tr("devolve o trabalho com um motivo"), True)
    c.add_argument("--reason", dest="motivo", metavar="TEXT", required=True, help=tr("o que o agente precisa corrigir"))
    c.add_argument("--step", dest="passo", metavar="STEP", help=tr("o que refazer, se houver mais de uma opção"))
    recebe_dados(c)
    comando("cancel", cmd_cancelar, tr("encerra uma execução"), True)


def _texto(valor):
    """Com "-", lê da entrada padrão: texto colado passa intacto, sem o shell interpretar."""
    return sys.stdin.read().strip() if valor == "-" else valor


def _conferir(a, nome, texto, caminhos=(), estado=None):
    """Procura dados sensíveis no que vai para os agentes, antes de gravar ou gastar.

    Devolve o texto, os anexos e o que guardar no estado da execução.
    """
    anexos, estado = ler_anexos(caminhos), estado or {}
    pecas = [(nome, texto or "")] + [(tr("nome do anexo {n}", n=n), x) for n, (x, _) in enumerate(anexos, 1)]
    codificacoes = {}
    for n, (arquivo, dados) in enumerate(anexos, 1):
        onde = tr("anexo {n}", n=n) if sensiveis.achar(arquivo) else arquivo
        aberto = sensiveis.abrir(dados)
        if aberto:
            codificacoes[len(pecas)] = n - 1, aberto[1]
            pecas.append((onde, aberto[0]))
        else:
            avisar(tr("Atenção: {onde}: não conferido, porque não é texto. Confira você se há dados sensíveis.", onde=onde))
    if a.mascarar:
        usados = dict(estado.get("marcadores", {}))
        textos, contagem = sensiveis.mascarar([t for _, t in pecas], usados)
        anexos = [(textos[1 + n], dados) for n, (_, dados) in enumerate(anexos)]
        for i, (n, codificacao) in codificacoes.items():
            anexos[n] = anexos[n][0], textos[i].encode(codificacao)
        if contagem:
            avisar(tr("Troquei por marcadores: {_contagem}. Os arquivos originais não mudaram.", _contagem=_contagem(contagem)))
        return textos[0] if texto else texto, anexos, {"marcadores": usados}
    achados = [(onde, sensiveis.achar(t)) for onde, t in pecas]
    achados = [(onde, x) for onde, x in achados if x]
    if achados and not a.aceitar_sensiveis:
        linhas = "\n".join(f"  {linha}" for onde, x in achados for linha in sensiveis.descrever(onde, x))
        raise Erro(tr("há dados sensíveis, e nada foi enviado.\n{linhas}\nPara trocar por marcadores: repita com --mask (os arquivos "
                     "originais não mudam)\nPara enviar como está: repita com --accept-sensitive", linhas=linhas))
    novos = [{"quando": carimbo(), "onde": onde, "tipos": dict(Counter(x.tipo for x in lista))} for onde, lista in achados]
    return texto, anexos, {"sensiveis_aceitos": estado.get("sensiveis_aceitos", []) + novos} if novos else {}


def _contagem(contagem):
    return ", ".join(f"{tr(tipo)} ({n})" for tipo, n in contagem.items())


# Squads que tinham nome em português até a versão 0.2.0.
SQUADS_ANTIGAS = {"incidente": "incident", "construcao": "build", "entrega": "delivery"}


def _slug(nome):
    """O nome atual de uma squad do pacote, a menos que a pessoa tenha uma com o nome antigo."""
    return nome if (SQUADS / nome).is_dir() else SQUADS_ANTIGAS.get(nome, nome)


def _carregar(slug):
    if not re.fullmatch(r"[a-z0-9][a-z0-9-]*", slug):
        raise Erro(tr("Squad '{slug}' não existe. Veja as disponíveis: {FDE} list", slug=slug, FDE=FDE))
    return carregar(SQUADS / slug, AGENTES)


def _limite(texto):
    try:
        valor = float(texto)
    except ValueError:
        valor = math.nan
    if not (math.isfinite(valor) and valor > 0):
        raise Erro(tr("O limite precisa ser um número maior que zero, e não '{texto}'.", texto=texto))
    return valor


def _escolher(id_):
    if id_:
        if not re.fullmatch(r"[\w-]+", id_) or not (EXECUCOES / id_).is_dir():
            raise Erro(tr("Execução '{id}' não encontrada.", id=id_))
        return Execucao.abrir(EXECUCOES / id_)
    abertas = Execucao.pendentes()
    if not abertas:
        raise Erro(tr("Nenhuma execução aberta. Para começar: {FDE} run <squad> \"pedido\"", FDE=FDE))
    if len(abertas) > 1:
        raise Erro(tr("Há mais de uma execução aberta. Informe qual:\n") + "\n".join(
            f"  {e.estado['id']}  {' '.join(e.estado['entrada'].split())[:60]}" for e in abertas))
    return abertas[0]


def cmd_lista(a):
    pastas = sorted(p for p in SQUADS.glob("*") if p.is_dir()) if SQUADS.is_dir() else []
    if not pastas:
        print(tr("Nenhuma squad instalada."))
    for p in pastas:
        try:
            d = _carregar(p.name)
            print(tr("{nome}: {descricao} (até US$ {limite:g})", nome=p.name, descricao=d["descricao"], limite=d["limite_usd"]))
        except Erro:
            print(tr("{name}: com problemas. Veja: {FDE} validate {name}", name=p.name, FDE=FDE))


def cmd_validar(a):
    a.squad = _slug(a.squad)
    d = _carregar(a.squad)
    print(tr("A squad '{squad}' é válida: {len} passos.", squad=a.squad, len=len(d['passos'])))


def cmd_rodar(a):
    a.squad = _slug(a.squad)
    d = _carregar(a.squad)
    a.entrada = _texto(a.entrada)
    if not a.entrada.strip():
        raise Erro(tr("Descreva o pedido. {entrada}", entrada=d['entrada']))
    if d["codigo"] == "obrigatorio" and not tem_codigo():
        raise Erro(tr("A squad '{squad}' precisa de um projeto com código.", squad=a.squad))
    if _construtores(d):
        problema = construcao.impedimento()
        if problema:
            raise Erro(tr("A squad '{squad}' não pode rodar aqui. {problema}", squad=a.squad, problema=problema))
        if construcao.nao_commitadas():
            avisar(tr("Atenção: há mudanças não commitadas. A squad parte do último commit e não as verá."))
    limite = _limite(a.limite) if a.limite is not None else d["limite_usd"]
    entrada, anexos, notas = _conferir(a, tr("pedido"), a.entrada, a.anexo)
    e = Execucao.criar(a.squad, d, entrada, limite, anexos)
    e.estado.update(notas)
    e.salvar()
    avisar(tr("Execução {id} (limite US$ {limite:.2f})", id=e.estado["id"], limite=limite))
    _seguir(e)


def _construtores(definicao):
    return [p["id"] for p in definicao["passos"] if p.get("para_cada")]


def cmd_continuar(a):
    a.orientacao = _texto(a.orientacao)
    e = _escolher(a.execucao)
    with e.trava():
        _exigir_aberta(e)
        if a.limite is not None:
            e.estado["limite_usd"] = _limite(a.limite)
        pausa = e.estado["pausa"]
        if pausa and pausa["tipo"] == "custo" and e.estado["limite_usd"] <= e.custo():
            raise Erro(tr("Já foram gastos US$ {custo:.2f}. Informe um limite maior: {FDE} continue --limit N", custo=e.custo(), FDE=FDE))
        if a.orientacao and not any(e.progresso(i) for i in _construtores(e.definicao)):
            raise Erro(tr("A orientação é para o programador, e a construção ainda não começou."))
        if a.aceitar_sensiveis and a.orientacao and sensiveis.achar(a.orientacao) and any(
                construcao.tem_barrados(e, i) for i in _construtores(e.definicao)):
            raise Erro(tr("O recado também tem dados sensíveis, e aceitar vale só para o código já apontado. Tire-os do recado."))
        liberados = construcao.liberar_sensiveis(e, bool(a.orientacao)) if a.aceitar_sensiveis else 0
        if a.aceitar_sensiveis and not liberados and not a.orientacao:
            raise Erro(tr("Não há nenhum dado sensível esperando para aceitar."))
        a.orientacao, _, notas = _conferir(a, tr("orientação"), a.orientacao, estado=e.estado)
        e.estado.update(notas)
        for i in _construtores(e.definicao):
            e.passo(i)["orientacao"] = a.orientacao  # vale só para esta retomada
        e.salvar()
    _seguir(e)


def _seguir(e):
    def interromper(*_):
        raise KeyboardInterrupt
    for sinal in (signal.SIGTERM, signal.SIGHUP):  # SIGHUP: a pessoa fechou o terminal
        signal.signal(sinal, interromper)
    executar(e, avisar)
    mostrar_situacao(e)


def _exigir_aberta(e):
    if e.estado["situacao"] in TERMINADAS:
        raise Erro(tr("A execução {id} já está concluída.", id=e.estado['id']) if e.estado["situacao"] == "concluida"
                   else tr("A execução {id} já está cancelada.", id=e.estado['id']))


def _exigir_decisao(e):
    _exigir_aberta(e)
    pausa = e.estado["pausa"]
    if not pausa or pausa["tipo"] not in ("checkpoint", "revisao"):
        raise Erro(tr("Não há nada esperando decisão. Para seguir: {FDE} continue {id}", FDE=FDE, id=e.estado['id']))
    return pausa, passo(e.definicao, pausa["passo"])


def cmd_aprovar(a):
    a.resposta = _texto(a.resposta)
    e = _escolher(a.execucao)
    with e.trava():
        pausa, p = _exigir_decisao(e)
        checkpoint = pausa["tipo"] == "checkpoint"
        if a.resposta and checkpoint and not p["aceita_resposta"]:
            raise Erro(tr("Este checkpoint é só sim ou não. Para pedir mudanças: {FDE} reject --reason \"...\"", FDE=FDE))
        anteriores = [i for i in ancestrais(e.definicao, p["id"]) if e.caminho_saida(i)]
        for i in anteriores:
            if not e.caminho_saida(i).is_file():
                raise Erro(tr("O arquivo {caminho_saida} sumiu. Recupere-o ou rejeite para refazer.", caminho_saida=e.caminho_saida(i)))
            if passo(e.definicao, i).get("produz") and e.mudou_desde_revisao(i):
                raise Erro(tr("{i} é um plano: o motor segue a lista original, e não o texto editado. Para mudar: {FDE} reject "
                             "--reason \"...\"", i=i, FDE=FDE))
        a.resposta, anexos, notas = _conferir(a, tr("resposta"), a.resposta, a.anexo, e.estado)
        e.estado.update(notas)
        e.anexar(anexos)
        for i in anteriores:
            if e.mudou_desde_revisao(i):
                e.aceitar_edicao(i)
                e.passo(i)["editado"] = True
                print(tr("Atenção: {i} mudou depois da revisão. Vale a versão editada.", i=i))
        if checkpoint:
            if p["aceita_resposta"]:
                e.gravar_saida(p["id"], a.resposta or tr("Aprovado sem comentários."))
            for origem, nome in p["publica"].items():
                if e.passo(origem)["situacao"] == "pulado":
                    print(tr("Nada a publicar em {nome}: {origem} foi pulado.", nome=nome, origem=origem))
                else:
                    print(tr("Publicado: {publicar}", publicar=e.publicar(origem, nome)))
        else:
            e.passo(p["id"])["ressalva"] = pausa["mensagem"] + (tr("\nDecisão: {resposta}", resposta=a.resposta) if a.resposta else "")
        e.passo(p["id"])["situacao"] = "concluido"
        e.estado["pausa"] = None
        acabou = all(s["situacao"] in ("concluido", "pulado") for s in e.estado["passos"].values())
        if acabou:
            e.estado["situacao"] = "concluida"
        e.salvar()
        branch = construcao.desmontar(e) if acabou else None
    if acabou:
        print(tr("Aprovado."))
        return mostrar_situacao(e, branch)
    print(tr("Aprovado. Para seguir: {FDE} continue {id}", FDE=FDE, id=e.estado['id']))


def _candidatos(e, p):
    """Passos que uma rejeição pode refazer: um revisor dá lugar ao que ele revisou."""
    achados = []
    for i in p["depende"]:
        d = passo(e.definicao, i)
        alvo = d.get("revisa") or i
        if "agente" in d and e.passo(alvo)["situacao"] != "pulado" and alvo not in achados:
            achados.append(alvo)
    return achados


def cmd_rejeitar(a):
    a.motivo = _texto(a.motivo)
    if not a.motivo.strip():
        raise Erro(tr("Diga o motivo: é o que o agente vai usar para corrigir."))
    e = _escolher(a.execucao)
    with e.trava():
        pausa, p = _exigir_decisao(e)
        a.motivo, _, notas = _conferir(a, tr("motivo"), a.motivo, estado=e.estado)
        e.estado.update(notas)
        critica = a.motivo
        if pausa["tipo"] == "revisao":
            candidatos = [p["revisa"]]
            critica += f"\n\n{pausa['mensagem']}"
        else:
            candidatos = _candidatos(e, p)
        if not candidatos:
            raise Erro(tr("Não há nenhum passo de agente logo antes deste checkpoint para refazer."))
        alvo = a.passo or (candidatos[0] if len(candidatos) == 1 else None)
        if alvo not in candidatos:
            raise Erro(tr("Informe o que refazer com --step: {x}", x=', '.join(candidatos)))
        reabrir(e, alvo, critica)
        e.passo(alvo)["voltas"] = 0
        e.estado["pausa"] = None
        e.salvar()
    print(tr("{alvo} será refeito com o seu motivo. Para seguir: {FDE} continue {id}", alvo=alvo, FDE=FDE, id=e.estado['id']))


def cmd_cancelar(a):
    e = _escolher(a.execucao)
    with e.trava():
        if e.estado["situacao"] in TERMINADAS and construcao.sobrou(e):  # uma limpeza que não terminou
            branch = construcao.desmontar(e)
            print(tr("Removi a cópia de trabalho que tinha sobrado. A branch {branch} continua.", branch=branch) if branch
                  else tr("Removi a cópia de trabalho que tinha sobrado."))
            return
        _exigir_aberta(e)
        e.estado.update(situacao="cancelada", pausa=None)
        e.salvar()
        branch = construcao.desmontar(e)
    print(tr("Execução {id} cancelada. Os arquivos continuam em {pasta}", id=e.estado['id'], pasta=e.pasta))
    if branch:
        print(tr("As tarefas prontas continuam na branch {branch}.", branch=branch))


def cmd_status(a):
    e = _escolher(a.execucao)
    print(f"{e.estado['id']}: {e.estado['entrada']}\n")
    marcas = {"concluido": "✓", "rodando": "→", "pulado": "-", "pendente": " "}
    for p in e.definicao["passos"]:
        s, gasto = e.passo(p["id"]), e.custo_do_passo(p["id"])
        custo = f" (US$ {gasto:.2f})" if gasto else ""
        print(f"  {marcas[s['situacao']]} {p['id']}{custo}{': ' + s['resumo'] if s['resumo'] else ''}")
        for n, t in enumerate((e.progresso(p["id"]) or {}).get("tarefas", []), 1):
            print(f"      {'✓' if t['situacao'] == 'pronta' else ' '} {n}. {t['titulo']}")
    mostrar_situacao(e)


def mostrar_situacao(e, branch=None):
    """Diz o que a pessoa precisa decidir e onde ler."""
    id_, pausa = e.estado["id"], e.estado["pausa"]
    linhas = ["", tr("Custo até aqui: US$ {custo:.2f} de US$ {limite_usd:.2f}", custo=e.custo(), limite_usd=e.estado['limite_usd'])]
    if e.estado["situacao"] == "concluida":
        linhas.append(tr("✓ Concluída. Arquivos em {pasta}", pasta=e.pasta))
        if branch:
            linhas.append(tr("A branch {branch} está pronta. Nada foi enviado: push e PR dependem de você.", branch=branch))
    elif e.estado["situacao"] == "cancelada":
        linhas.append(tr("Cancelada."))
    elif not pausa:
        linhas.append(tr("Para seguir: {FDE} continue {id}", FDE=FDE, id=id_))
    elif pausa["tipo"] == "falha":
        linhas += [tr("⏸ {passo} falhou: {mensagem}", passo=pausa['passo'], mensagem=pausa['mensagem']), tr("Para tentar de novo: {FDE} continue {id}", FDE=FDE, id=id_)]
        if construcao.tem_barrados(e, pausa["passo"]):
            linhas.append(tr("Se não for segredo de verdade, aceite o que foi apontado: {FDE} continue {id} --accept-sensitive", FDE=FDE, id=id_))
        if e.progresso(pausa["passo"]):
            linhas.append(tr("Com um recado ao programador: {FDE} continue {id} --guidance \"...\"", FDE=FDE, id=id_))
    elif pausa["tipo"] == "custo":
        linhas += [f"⏸ {pausa['mensagem']}", tr("Para seguir: {FDE} continue {id} --limit N", FDE=FDE, id=id_)]
    else:
        linhas += _decisao(e, pausa, id_)
    avisar("\n".join(linhas))


def _decisao(e, pausa, id_):
    p = passo(e.definicao, pausa["passo"])
    linhas = [f"⏸ {pausa['passo']}: {pausa['mensagem']}", "", tr("Leia antes de decidir:")]
    a_ler = []
    for i in ([p["id"]] if pausa["tipo"] == "revisao" else p["depende"]):
        a_ler += [x for x in (passo(e.definicao, i).get("revisa"), i) if x and e.caminho_saida(x) and x not in a_ler]
    for i in a_ler:
        documento = e.caminho_saida(i)
        linhas.append(f"  {documento}")
        if documento.is_file():
            achados = sensiveis.achar(documento.read_text(encoding="utf-8", errors="replace"))
            linhas += [tr("    atenção: {x}", x=x) for x in sensiveis.descrever(documento.name, achados)]
        linhas += [tr("    pendência: {x}", x=x) for x in e.passo(i)["pendencias"]]
        if e.progresso(i):
            linhas.append(tr("    código para experimentar, até a sua decisão: {arvore}", arvore=e.arvore))
    resposta = " --answer \"...\"" if p.get("aceita_resposta") else ""
    linhas += ["", tr("Aprovar:  {FDE} approve {id}{resposta}", FDE=FDE, id=id_, resposta=resposta), tr("Devolver: {FDE} reject {id} --reason \"...\"", FDE=FDE, id=id_)]
    return linhas
