"""O motor: decide a ordem, roda agentes em paralelo e para quando a pessoa precisa decidir."""
from concurrent.futures import FIRST_COMPLETED, ThreadPoolExecutor, wait

import agente
import construcao
from definicao import dependentes
from execucao import carimbo
from nucleo import tem_codigo, tr

PARALELOS = 3
TENTATIVAS = 2
VOLTAS = 2
PRONTOS = ("concluido", "pulado")


def executar(execucao, avisar):
    """Roda até um checkpoint, uma pausa ou o fim."""
    with execucao.trava():
        e = execucao.estado
        pausa = e["pausa"]
        if e["situacao"] in ("concluida", "cancelada") or (pausa and pausa["tipo"] in ("checkpoint", "revisao")):
            return  # só uma decisão da pessoa muda isso
        e.update(situacao="rodando", pausa=None)
        execucao.salvar()
        construcao.registrar_nao_commitadas(execucao)
        _Rodada(execucao, avisar).rodar()


def reabrir(execucao, passo_id, critica):
    """O passo e tudo o que dependia dele voltam a pendente. As versões antigas ficam."""
    for i in dependentes(execucao.definicao, passo_id):
        execucao.passo(i).update(situacao="pendente", critica=None, veredito=None, ressalva=None, voltas=0)
    execucao.passo(passo_id).update(situacao="pendente", critica=critica)


class _Rodada:
    """Só a thread principal mexe no estado; as outras apenas esperam os agentes."""

    def __init__(self, execucao, avisar):
        self.execucao, self.avisar = execucao, avisar
        self.passos = {p["id"]: p for p in execucao.definicao["passos"]}
        self.rodando = {}  # future -> id
        self.falhas = {}
        self.pausa = None

    def rodar(self):
        with ThreadPoolExecutor(max_workers=PARALELOS) as pool:
            try:
                while True:
                    if not self.pausa:
                        self._iniciar_prontos(pool)
                    if not self.rodando:
                        break
                    for f in wait(self.rodando, return_when=FIRST_COMPLETED).done:
                        self._receber(self.rodando.pop(f), f.result())
                        self.execucao.salvar()
            except BaseException:
                agente.encerrar_todos()  # senão o pool esperaria os agentes até o fim
                raise
        self._fechar()

    def _prontos(self, tipo):
        em_curso = set(self.rodando.values())
        return [p for i, p in self.passos.items()
                if tipo in p and i not in em_curso and self.execucao.passo(i)["situacao"] == "pendente"
                and all(self.execucao.passo(d)["situacao"] in PRONTOS for d in p["depende"])]

    def _iniciar_prontos(self, pool):
        while self._pular_sem_codigo():
            pass  # pular um passo pode liberar outro que também será pulado
        for p in self._prontos("agente"):
            if len(self.rodando) == PARALELOS:
                return
            e = self.execucao
            if e.custo() >= e.estado["limite_usd"]:
                self._pausar("custo", p["id"], tr("A execução já gastou US$ {custo:.2f}, e o limite é US$ {limite_usd:.2f}.", custo=e.custo(), limite_usd=e.estado['limite_usd']))
                return
            e.passo(p["id"]).update(situacao="rodando", inicio=carimbo(), fim=None)
            e.salvar()
            self.avisar(f"→ {p['id']} ({p['agente']})")
            futuro = (pool.submit(construcao.construir, e, p, self.avisar) if p["para_cada"]
                      else pool.submit(agente.chamar, e, p))
            self.rodando[futuro] = p["id"]

    def _pular_sem_codigo(self):
        prontos = self._prontos("agente")
        motivos = {p["id"]: tr("{revisa} foi pulado", revisa=p['revisa']) for p in prontos
                   if p["revisa"] and self.execucao.passo(p["revisa"])["situacao"] == "pulado"}
        exigentes = [p["id"] for p in prontos if p["requer_codigo"]]
        if exigentes and not tem_codigo():
            motivos.update(dict.fromkeys(exigentes, tr("o projeto ainda não tem código")))
        if not motivos:
            return False
        for i, motivo in motivos.items():
            self.execucao.passo(i)["situacao"] = "pulado"
            self.avisar(tr("- {i}: pulado, {motivo}", i=i, motivo=motivo))
        self.execucao.salvar()
        return True

    def _receber(self, i, r):
        p = self.execucao.passo(i)
        p["custo_usd"] = round(p["custo_usd"] + r.custo_usd, 6)
        p.update(fim=carimbo(), session_id=r.session_id or p["session_id"])
        if p["situacao"] != "rodando":
            self.avisar(tr("- {i}: descartado, partiu de uma versão que foi reprovada", i=i))
            return
        p["situacao"] = "pendente"
        if r.pausa:
            self.avisar(f"⏸ {i}: {r.erro}")
            self._pausar(r.pausa, i, r.erro)
            return
        if not r.ok:
            self.falhas[i] = self.falhas.get(i, 0) + 1
            if self.falhas[i] < TENTATIVAS:
                self.avisar(tr("! {i}: {erro} Tentando de novo.", i=i, erro=r.erro))
            else:
                self.avisar(f"✗ {i}: {r.erro}")
                self._pausar("falha", i, r.erro)
            return
        self.falhas.pop(i, None)
        self.execucao.gravar_saida(i, r.dados["documento"])
        if self.passos[i]["produz"]:
            self.execucao.gravar_dados(i, {c: r.dados[c] for c in agente.TAREFAS})
        p.update(resumo=r.dados["resumo"], pendencias=r.dados["pendencias"], critica=None,
                 veredito=r.dados.get("veredito") if self.passos[i]["revisa"] else None)
        if p["veredito"] == "reprovado":
            self._reprovar(i, r.dados)
        else:
            p["situacao"] = "concluido"
            self.avisar(tr("✓ {i} (US$ {custo_do_passo:.2f}): {resumo}", i=i, custo_do_passo=self.execucao.custo_do_passo(i), resumo=p['resumo']))

    def _reprovar(self, revisor, dados):
        alvo = self.passos[revisor]["revisa"]
        motivos = "\n".join(f"- {m}" for m in dados["motivos"]) or dados["documento"]
        voltas = self.execucao.passo(alvo)["voltas"]
        if voltas >= VOLTAS:
            self.avisar(tr("✗ {revisor}: reprovou {alvo} de novo", revisor=revisor, alvo=alvo))
            self._pausar("revisao", revisor, tr("{revisor} reprovou {alvo} depois de {VOLTAS} correções:\n{motivos}", revisor=revisor, alvo=alvo, VOLTAS=VOLTAS, motivos=motivos))
            return
        self.avisar(tr("↺ {revisor}: devolveu {alvo} ({x} de {VOLTAS})", revisor=revisor, alvo=alvo, x=voltas + 1, VOLTAS=VOLTAS))
        reabrir(self.execucao, alvo, motivos)
        self.execucao.passo(alvo)["voltas"] = voltas + 1

    def _pausar(self, tipo, passo, mensagem):
        self.pausa = self.pausa or {"tipo": tipo, "passo": passo, "mensagem": mensagem}

    def _fechar(self):
        checkpoints = self._prontos("checkpoint")
        if not self.pausa and checkpoints:
            self._pausar("checkpoint", checkpoints[0]["id"], checkpoints[0]["checkpoint"])
        self.execucao.estado.update(situacao="pausada" if self.pausa else "concluida", pausa=self.pausa)
        self.execucao.salvar()
