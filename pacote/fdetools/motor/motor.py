"""O motor: decide a ordem, roda agentes em paralelo e para quando a pessoa precisa decidir."""
from concurrent.futures import FIRST_COMPLETED, ThreadPoolExecutor, wait

import agente
import construcao
from definicao import dependentes
from execucao import carimbo
from nucleo import tem_codigo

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
                self._pausar("custo", p["id"], f"A execução já gastou US$ {e.custo():.2f}, "
                                               f"e o limite é US$ {e.estado['limite_usd']:.2f}.")
                return
            e.passo(p["id"]).update(situacao="rodando", inicio=carimbo(), fim=None)
            e.salvar()
            self.avisar(f"→ {p['id']} ({p['agente']})")
            futuro = (pool.submit(construcao.construir, e, p, self.avisar) if p["para_cada"]
                      else pool.submit(agente.chamar, e, p))
            self.rodando[futuro] = p["id"]

    def _pular_sem_codigo(self):
        prontos = self._prontos("agente")
        motivos = {p["id"]: f"{p['revisa']} foi pulado" for p in prontos
                   if p["revisa"] and self.execucao.passo(p["revisa"])["situacao"] == "pulado"}
        exigentes = [p["id"] for p in prontos if p["requer_codigo"]]
        if exigentes and not tem_codigo():
            motivos.update(dict.fromkeys(exigentes, "o projeto ainda não tem código"))
        if not motivos:
            return False
        for i, motivo in motivos.items():
            self.execucao.passo(i)["situacao"] = "pulado"
            self.avisar(f"- {i}: pulado, {motivo}")
        self.execucao.salvar()
        return True

    def _receber(self, i, r):
        p = self.execucao.passo(i)
        p["custo_usd"] = round(p["custo_usd"] + r.custo_usd, 6)
        p.update(fim=carimbo(), session_id=r.session_id or p["session_id"])
        if p["situacao"] != "rodando":
            self.avisar(f"- {i}: descartado, partiu de uma versão que foi reprovada")
            return
        p["situacao"] = "pendente"
        if r.pausa:
            self.avisar(f"⏸ {i}: {r.erro}")
            self._pausar(r.pausa, i, r.erro)
            return
        if not r.ok:
            self.falhas[i] = self.falhas.get(i, 0) + 1
            if self.falhas[i] < TENTATIVAS:
                self.avisar(f"! {i}: {r.erro} Tentando de novo.")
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
            self.avisar(f"✓ {i} (US$ {self.execucao.custo_do_passo(i):.2f}): {p['resumo']}")

    def _reprovar(self, revisor, dados):
        alvo = self.passos[revisor]["revisa"]
        motivos = "\n".join(f"- {m}" for m in dados["motivos"]) or dados["documento"]
        voltas = self.execucao.passo(alvo)["voltas"]
        if voltas >= VOLTAS:
            self.avisar(f"✗ {revisor}: reprovou {alvo} de novo")
            self._pausar("revisao", revisor, f"{revisor} reprovou {alvo} depois de {VOLTAS} correções:\n{motivos}")
            return
        self.avisar(f"↺ {revisor}: devolveu {alvo} ({voltas + 1} de {VOLTAS})")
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
