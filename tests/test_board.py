import fcntl, http.client, json, os, re, signal, socket, subprocess, sys, threading, time, unittest
from unittest import mock
from apoio import ComWorkspace
from apoio_construcao import ComConstrucao, REPROVA, faz

INV, REV = "fde-investigador", "fde-revisor"
PASSOS = [
    {"id": "a", "agente": INV},
    {"id": "b", "agente": INV},
    {"id": "c", "agente": INV, "depende": ["a", "b"]},
    {"id": "rev", "agente": REV, "depende": ["c"], "revisa": "c"},
    {"id": "ok", "checkpoint": "Aprovar?", "depende": ["rev"], "aceita_resposta": True},
]


def esperar(condicao, limite=10):
    fim = time.time() + limite
    while time.time() < fim:
        valor = condicao()
        if valor:
            return valor
        time.sleep(0.05)
    raise AssertionError("não aconteceu a tempo")


class ComBoard(ComWorkspace):
    def importar(self):
        self.importar_motor()
        sys.modules.pop("board", None)
        import board
        self.board = board

    def passo(self, r, id_):
        return next(p for p in r["atual"]["passos"] if p["id"] == id_)


class TestRetrato(ComBoard):
    def setUp(self):
        super().setUp()
        self.claude_falso(); self.squad("t", PASSOS); self.importar()

    def viva(self, e):
        trava = e.trava(); trava.__enter__(); self.addCleanup(trava.__exit__, None, None, None)

    def morta(self, e):
        p = subprocess.Popen([sys.executable, "-c", ""]); p.wait()
        (e.pasta / "trava.pid").write_text(str(p.pid))

    def test_sem_execucoes(self):
        self.assertEqual(self.board.retrato(), {"execucoes": [], "atual": None})

    def test_paralelos_na_mesma_coluna(self):
        e = self.criar_execucao()
        for i in "ab":
            e.passo(i).update(situacao="rodando", inicio=self.execucao.carimbo())
        e.salvar(); self.viva(e)
        r = self.board.retrato()
        self.assertEqual(r["atual"]["situacao"], "rodando")
        self.assertEqual([p["coluna"] for p in r["atual"]["passos"]], [0, 0, 1, 2, 3])
        self.assertEqual(self.passo(r, "a")["situacao"], "rodando")
        self.assertAlmostEqual(self.passo(r, "a")["inicio"], time.time(), delta=3)
        self.assertEqual(self.passo(r, "c")["situacao"], "pendente")

    def test_motor_morto_aparece_como_interrompida(self):
        e = self.criar_execucao()
        e.passo("a").update(situacao="rodando", inicio=self.execucao.carimbo()); e.salvar(); self.morta(e)
        r = self.board.retrato()
        self.assertEqual(r["atual"]["situacao"], "interrompida")
        self.assertEqual(self.passo(r, "a")["situacao"], "interrompido")
        self.assertEqual(r["atual"]["comandos"], [f".fdetools/fde squad continuar {e.estado['id']}"])

    def test_numero_de_processo_reaproveitado_por_outro_programa(self):
        e = self.criar_execucao()
        (e.pasta / "trava.pid").write_text(str(os.getpid()))  # existe, mas não é um motor com a trava
        self.assertEqual(self.board.retrato()["atual"]["situacao"], "interrompida")
        with e.trava():
            self.assertEqual(self.board.retrato()["atual"]["situacao"], "rodando")

    def test_recem_criada_nao_parece_interrompida(self):
        e = self.criar_execucao()
        self.assertEqual(self.board.retrato()["atual"]["situacao"], "rodando")
        os.utime(e.pasta / "estado.json", (1, 1))
        self.assertEqual(self.board.retrato()["atual"]["situacao"], "interrompida")

    def test_pausas(self):
        e = self.criar_execucao()
        id_ = e.estado["id"]
        for tipo, passo, situacao, comandos in (
                ("checkpoint", "ok", "decisao", [f'aprovar {id_} --resposta "..."', f'rejeitar {id_} --motivo "..."']),
                ("revisao", "rev", "decisao", [f"aprovar {id_}", f'rejeitar {id_} --motivo "..."']),
                ("falha", "a", "falha", [f"continuar {id_}"]),
                ("custo", "a", "custo", [f"continuar {id_} --limite VALOR"])):
            e.estado.update(situacao="pausada", pausa={"tipo": tipo, "passo": passo, "mensagem": "MSG"}); e.salvar()
            r = self.board.retrato()
            self.assertEqual(r["atual"]["situacao"], situacao)
            self.assertEqual(r["atual"]["aviso"], "MSG")
            self.assertEqual(r["atual"]["comandos"], [f".fdetools/fde squad {c}" for c in comandos])
            self.assertEqual(self.passo(r, passo)["situacao"], "esperando")

    def test_aprovada_e_ainda_nao_retomada(self):
        e = self.criar_execucao()
        e.estado.update(situacao="pausada", pausa=None); e.salvar(); self.morta(e)
        r = self.board.retrato()["atual"]
        self.assertEqual((r["situacao"], r["comandos"]), ("parada", [f".fdetools/fde squad continuar {e.estado['id']}"]))

    def test_detalhes_do_passo_de_uma_execucao_real(self):
        self.roteiro({"c": [{"dados": {"resumo": "RESUMO", "pendencias": ["PEND"]}, "custo": 0.5}]})
        self.fde("squad", "rodar", "t", "pedido")
        r = self.board.retrato()
        c = self.passo(r, "c")
        self.assertEqual((c["agente"], c["situacao"], c["resumo"], c["pendencias"], c["custo"]),
                         (INV, "concluido", "RESUMO", ["PEND"], 0.5))
        self.assertTrue(c["documento"].endswith("/c/v1.md"))
        self.assertGreaterEqual(c["fim"], c["inicio"])
        self.assertAlmostEqual(r["atual"]["custo"], 0.53)
        self.assertEqual((r["atual"]["limite"], r["atual"]["entrada"]), (5, "pedido"))

    def test_prefere_a_que_roda_e_aceita_escolha(self):
        velha, nova = self.criar_execucao(), self.criar_execucao()
        nova.estado["situacao"] = "concluida"; nova.salvar(); self.viva(velha)
        r = self.board.retrato()
        self.assertEqual(r["atual"]["id"], velha.estado["id"])
        self.assertEqual([x["id"] for x in r["execucoes"]], [nova.estado["id"], velha.estado["id"]])
        self.assertEqual(self.board.retrato(nova.estado["id"])["atual"]["id"], nova.estado["id"])
        self.assertEqual(self.board.retrato("../../x")["atual"]["id"], velha.estado["id"])
        velha.estado["situacao"] = "cancelada"; velha.salvar()
        self.assertEqual(self.board.retrato()["atual"]["id"], nova.estado["id"])

    def test_corrompida_nao_derruba_as_outras(self):
        ruim, incompleta, binaria, sem_data, fechada, boa = (self.criar_execucao() for _ in range(6))
        (ruim.pasta / "estado.json").write_text("{")
        (incompleta.pasta / "estado.json").write_text("{}")
        (binaria.pasta / "estado.json").write_bytes(b'{"id": "\xff"}')
        sem_data.estado["criada"] = None; sem_data.salvar()
        (fechada.pasta / "estado.json").chmod(0)
        self.assertEqual([x["id"] for x in self.board.retrato()["execucoes"]], [boa.estado["id"]])

    def test_resposta_so_muda_quando_algo_muda(self):
        e = self.criar_execucao()
        e.passo("a").update(situacao="rodando", inicio=self.execucao.carimbo()); e.salvar(); self.viva(e)
        antes = self.board.retrato(); time.sleep(1.1)
        self.assertEqual(self.board.retrato(), antes)

    def test_motor_espera_o_board_terminar_de_olhar_a_trava(self):
        e = self.criar_execucao()
        olhando = open(e.pasta / "trava.pid", "w")
        fcntl.flock(olhando, fcntl.LOCK_SH)
        threading.Timer(0.15, olhando.close).start()
        with e.trava():
            with self.assertRaisesRegex(self.nucleo.Erro, "em andamento"), e.trava():
                pass

    def test_motor_que_termina_durante_a_leitura_nao_parece_interrompido(self):
        e = self.criar_execucao(); self.morta(e)
        original = self.board._motor_vivo

        def terminar(alvo):
            e.estado["situacao"] = "concluida"; e.salvar()
            return original(alvo)
        with mock.patch.object(self.board, "_motor_vivo", terminar):
            self.assertEqual(self.board.retrato()["atual"]["situacao"], "concluida")

    def test_resultado_de_uma_versao_devolvida_e_marcado_como_anterior(self):
        self.fde("squad", "rodar", "t", "p")
        self.assertFalse(self.passo(self.board.retrato(), "c")["anterior"])
        self.fde("squad", "rejeitar", "--motivo", "MOTIVO")
        c = self.passo(self.board.retrato(), "c")
        self.assertEqual((c["anterior"], c["critica"]), (True, "MOTIVO"))

    def test_nao_mexe_na_execucao(self):
        e = self.criar_execucao()
        with e.trava():
            antes = {p: p.read_bytes() for p in e.pasta.rglob("*") if p.is_file()}
            self.board.retrato()
            self.assertEqual({p: p.read_bytes() for p in e.pasta.rglob("*") if p.is_file()}, antes)


class TestConstrucaoNoBoard(ComConstrucao, ComBoard):
    def test_fases_e_tarefas(self):
        self.comecar({"construir-t1": [faz(1), faz(1)], "construir-t1-revisao": [REPROVA, {}]}, preparar="true", aprovar=False)
        self.s("aprovar"); self.importar()
        e = self.execucao.Execucao.abrir(self.exec)
        vistos, original = [], self.execucao.Execucao.gravar_progresso

        def espiao(alvo, passo, dados):
            original(alvo, passo, dados)
            f = dados.get("fase") or {}
            item = (f.get("nome"), f.get("tarefa"))
            if not vistos or vistos[-1] != item:
                vistos.append(item)
                if item == ("revisando", 1):
                    self.meio = self.board.retrato()
        with mock.patch.object(self.execucao.Execucao, "gravar_progresso", espiao):
            self.motor.executar(e, lambda _: None)
        uma = lambda n: [("programando", n), ("testando", n), ("revisando", n)]
        self.assertEqual([v for v in vistos if v[0]],
                         [("preparando", None), ("conferindo", None), *uma(1), *uma(1), *uma(2)])
        self.assertIsNone(self.progresso()["fase"])
        c = self.passo(self.meio, "construir")
        self.assertEqual((c["fase"]["nome"], c["fase"]["tarefa"], c["revisor"]), ("revisando", 1, REV))
        self.assertEqual([(t["titulo"], t["situacao"]) for t in c["tarefas"]], [("Tarefa 1", "rodando"), ("Tarefa 2", "pendente")])
        c = self.passo(self.board.retrato(), "construir")
        self.assertIsNone(c["fase"])
        self.assertEqual([t["situacao"] for t in c["tarefas"]], ["pronta", "pronta"])

    def test_progresso_de_versao_antiga(self):
        self.comecar(); self.importar()
        caminho = self.exec / "construir/progresso.json"
        p = json.loads(caminho.read_text()); p.pop("fase"); caminho.write_text(json.dumps(p))
        e = self.execucao.Execucao.abrir(self.exec)
        with e.trava():
            e.estado["pausa"] = None
            e.passo("construir").update(situacao="rodando"); e.salvar()
            c = self.passo(self.board.retrato(), "construir")
        self.assertEqual((c["situacao"], c["fase"]), ("rodando", None))


class TestServidor(ComBoard):
    def subir(self, *args):
        # rodar.sh lança as suítes com &, e o shell faz esses processos ignorarem o Ctrl+C: aqui ele volta a valer.
        p = subprocess.Popen([sys.executable, "-u", str(self.base / "motor/fde.py"), "board", "--sem-abrir", *args],
                             preexec_fn=lambda: signal.signal(signal.SIGINT, signal.SIG_DFL), stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, env=self.env, cwd=self.raiz)
        self.addCleanup(p.stdout.close); self.addCleanup(p.wait); self.addCleanup(p.kill)
        linha = p.stdout.readline()
        self.assertRegex(linha, r"http://127\.0\.0\.1:\d+")
        return p, int(re.search(r":(\d+)", linha.split("//")[1]).group(1))

    def pedir(self, porta, caminho="/api/estado", metodo="GET", **cabecalhos):
        c = http.client.HTTPConnection("127.0.0.1", porta, timeout=5)
        try:
            c.request(metodo, caminho, headers=cabecalhos)
            r = c.getresponse()
            return r.status, r.read().decode(), r.headers
        finally:
            c.close()

    def livre(self):
        with socket.socket() as s:
            s.bind(("127.0.0.1", 0))
            return s.getsockname()[1]

    def test_pagina_dados_e_recusas(self):
        _, porta = self.subir("--porta", str(self.livre()))
        codigo, pagina, cab = self.pedir(porta, "/")
        self.assertEqual(codigo, 200)
        self.assertIn("<!DOCTYPE html>", pagina)
        self.assertIn("default-src 'none'", cab["Content-Security-Policy"])
        codigo, corpo, cab = self.pedir(porta)
        self.assertEqual((codigo, json.loads(corpo)), (200, {"execucoes": [], "atual": None}))
        self.assertNotIn("Access-Control-Allow-Origin", cab)
        for host in ("malicioso.example", f"malicioso.example:{porta}", ""):
            self.assertEqual(self.pedir(porta, Host=host)[0], 403, host)
        self.assertEqual(self.pedir(porta, Host=f"localhost:{porta}")[0], 200)
        self.assertEqual(self.pedir(porta, "/../nucleo.py")[0], 404)
        for metodo in ("POST", "PUT", "DELETE"):
            self.assertEqual(self.pedir(porta, metodo=metodo)[0], 501)

    def test_porta_ocupada_por_quem_escuta_em_qualquer_endereco(self):
        for familia, endereco in ((socket.AF_INET, "0.0.0.0"), (socket.AF_INET, "127.0.0.1"), (socket.AF_INET6, "::1")):
            with self.subTest(endereco), socket.socket(familia) as s:
                try:
                    s.bind((endereco, 0))
                except OSError:
                    continue  # máquina sem IPv6
                s.listen()
                self.assertIn("ocupada", self.fde("board", "--sem-abrir", "--porta", str(s.getsockname()[1]), ok=False))

    def test_sem_porta_escolhe_a_proxima_livre(self):
        _, primeira = self.subir()
        _, segunda = self.subir()
        self.assertNotEqual(primeira, segunda)

    def test_navegador_que_prende_o_terminal_nao_impede_a_pagina(self):
        self.importar()
        porta, respostas = self.livre(), []

        def navegador(endereco):
            respostas.append(self.pedir(porta)[0])
            os.kill(os.getpid(), signal.SIGINT)
        antigo = signal.signal(signal.SIGINT, signal.default_int_handler)
        self.addCleanup(signal.signal, signal.SIGINT, antigo)
        with mock.patch.object(self.board.webbrowser, "open", navegador), mock.patch("builtins.print"):
            self.board.servir(str(porta))
        self.assertEqual(respostas, [200])

    def test_porta_invalida(self):
        for porta in ("0", "70000", "x"):
            self.assertIn("porta", self.fde("board", "--sem-abrir", "--porta", porta, ok=False))

    def test_ctrl_c_encerra_sem_falar_em_retomar(self):
        p, _ = self.subir()
        p.send_signal(signal.SIGINT)
        saida = p.communicate(timeout=10)[0]
        self.assertEqual(p.returncode, 0)
        self.assertIn("continua", saida); self.assertNotIn("Traceback", saida); self.assertNotIn("retomar", saida)

    def test_acompanha_uma_execucao_ao_vivo(self):
        self.squad("t", PASSOS); self.claude_falso({"a": [{"dormir": 1.5}], "b": [{"dormir": 1.5}]})
        _, porta = self.subir()
        motor = subprocess.Popen([sys.executable, str(self.base / "motor/fde.py"), "squad", "rodar", "t", "p"],
                                 stdout=subprocess.DEVNULL, env=self.env, cwd=self.raiz)
        self.addCleanup(motor.wait); self.addCleanup(motor.kill)

        def estado():
            return json.loads(self.pedir(porta)[1])["atual"]
        esperar(lambda: (estado() or {}).get("situacao") == "rodando"
                and [p["situacao"] for p in estado()["passos"]][:2] == ["rodando", "rodando"])
        esperar(lambda: estado()["situacao"] == "decisao")


if __name__ == "__main__":
    unittest.main()
