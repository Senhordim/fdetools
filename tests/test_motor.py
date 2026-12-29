import json, os, signal, subprocess, sys, time, unittest
from apoio import ComWorkspace

INV, REV = "fde-investigador", "fde-revisor"


def ag(i, *depende, **k):
    return {"id": i, "agente": INV, "depende": list(depende), **k}


def rev(i, alvo):
    return {"id": i, "agente": REV, "depende": [alvo], "revisa": alvo}


def reprova(*motivos):
    return {"dados": {"veredito": "reprovado", "motivos": list(motivos)}}


class TestMotor(ComWorkspace):
    def preparar(self, passos, roteiro=None, limite=5):
        self.claude_falso(roteiro); self.squad("t", passos); self.importar_motor()
        self.avisos = []
        self.e = self.criar_execucao(limite=limite)
        return self.e

    def executar(self):
        self.motor.executar(self.e, self.avisos.append)
        salvo = json.loads((self.e.pasta / "estado.json").read_text())
        self.assertEqual(salvo, self.e.estado)
        return self.e.estado

    def contagem(self, passo):
        return len(self.chamadas(passo))

    def test_sem_nada_pendente_conclui(self):
        self.preparar([ag("a")])
        self.assertEqual(self.executar()["situacao"], "concluida")
        self.assertEqual((self.e.pasta / "a/v1.md").read_text(), "doc a 1\n")
        self.executar()
        self.assertEqual(self.contagem("a"), 1)

    def test_respeita_dependencias(self):
        self.preparar([ag("b", "a"), ag("a")])
        self.executar()
        self.assertIn(str(self.e.pasta / "a/v1.md"), self.chamadas("b")[0]["pedido"])

    def test_independentes_rodam_em_paralelo(self):
        self.preparar([ag("a"), ag("b")], {"a": [{"esperar_por": "b"}], "b": [{"esperar_por": "a"}]})
        self.assertEqual(self.executar()["situacao"], "concluida")

    def test_no_maximo_tres_ao_mesmo_tempo(self):
        ids = list("abcde")
        self.preparar([ag(i) for i in ids], {i: [{"dormir": 0.5}] for i in ids})
        self.executar()
        self.assertEqual(max(int(p.read_text()) for p in self.falso.glob("pico-*")), 3)

    def test_falha_tenta_de_novo_e_segue(self):
        self.preparar([ag("a")], {"a": [{"codigo": 1, "custo": 0.5}, {"custo": 0.25}]})
        self.assertEqual(self.executar()["situacao"], "concluida")
        self.assertEqual(self.e.passo("a")["custo_usd"], 0.75)

    def test_segunda_falha_pausa_e_o_irmao_termina(self):
        self.preparar([ag("a"), ag("b")], {"a": [{"codigo": 1}], "b": [{"dormir": 1}]})
        s = self.executar()
        self.assertEqual((s["situacao"], s["pausa"]["tipo"], s["pausa"]["passo"]), ("pausada", "falha", "a"))
        self.assertEqual(self.contagem("a"), 2)
        self.assertEqual(s["passos"]["b"]["situacao"], "concluido")

    def test_continuar_depois_de_falha_tenta_de_novo(self):
        self.preparar([ag("a")], {"a": [{"codigo": 1}, {"codigo": 1}, {}]})
        self.executar()
        self.assertEqual(self.executar()["situacao"], "concluida")

    def test_reprovado_refaz_com_critica(self):
        self.preparar([ag("a"), rev("r", "a"), ag("fim", "r")], {"r": [reprova("falta métrica"), {}]})
        self.assertEqual(self.executar()["situacao"], "concluida")
        self.assertEqual((self.e.passo("a")["versao"], self.e.passo("a")["voltas"]), (2, 1))
        self.assertIn("falta métrica", self.chamadas("a")[1]["pedido"])
        self.assertIn("a/v2.md", self.chamadas("r")[1]["pedido"])
        self.assertEqual(self.contagem("fim"), 1)

    def test_reprovado_sem_motivos_usa_o_parecer(self):
        self.preparar([ag("a"), rev("r", "a")], {"r": [{"dados": {"veredito": "reprovado", "documento": "PARECER"}}, {}]})
        self.executar()
        self.assertIn("PARECER", self.chamadas("a")[1]["pedido"])

    def test_terceira_reprovacao_pausa(self):
        self.preparar([ag("a"), rev("r", "a"), ag("fim", "r")], {"r": [reprova("não")]})
        s = self.executar()
        self.assertEqual((s["pausa"]["tipo"], s["pausa"]["passo"]), ("revisao", "r"))
        self.assertEqual((self.contagem("a"), self.contagem("r"), self.contagem("fim")), (3, 3, 0))
        self.executar()  # sem decisão da pessoa, nada anda
        self.assertEqual(self.contagem("r"), 3)

    def test_quem_usou_versao_reprovada_roda_de_novo(self):
        # "lento" depende direto de "a" e ainda está rodando quando o revisor reprova.
        self.preparar([ag("a"), rev("r", "a"), ag("lento", "a")], {"r": [reprova("x"), {}], "lento": [{"dormir": 1}, {}]})
        self.assertEqual(self.executar()["situacao"], "concluida")
        self.assertEqual(self.contagem("lento"), 2)
        self.assertIn("a/v2.md", self.chamadas("lento")[1]["pedido"])

    def test_limite_de_custo_pausa_antes_do_proximo(self):
        self.preparar([ag("a"), ag("b", "a")], {"a": [{"custo": 2}]}, limite=2)
        s = self.executar()
        self.assertEqual(s["pausa"]["tipo"], "custo")
        self.assertEqual(self.contagem("b"), 0)

    def test_sem_codigo_pula_o_passo_e_libera_os_dependentes(self):
        self.preparar([ag("cod", requer_codigo=True), ag("b", "cod")])
        self.assertEqual(self.executar()["situacao"], "concluida")
        self.assertEqual((self.contagem("cod"), self.contagem("b")), (0, 1))
        self.assertTrue(any("cod" in a and "pulado" in a for a in self.avisos), self.avisos)
        self.assertIn("pulado", self.chamadas("b")[0]["pedido"])

    def test_checkpoint_espera_os_paralelos_terminarem(self):
        self.preparar([ag("a"), {"id": "ok", "checkpoint": "?", "depende": ["a"]}, ag("b"), ag("c", "b"), ag("fim", "ok")],
                      {"b": [{"dormir": 0.5}]})
        s = self.executar()
        self.assertEqual((s["pausa"]["tipo"], s["pausa"]["passo"]), ("checkpoint", "ok"))
        self.assertEqual(s["passos"]["c"]["situacao"], "concluido")
        self.assertEqual(self.contagem("fim"), 0)
        self.executar()
        self.assertEqual(self.contagem("fim"), 0)

    PLANO = {"tarefas": [{"titulo": "Somar", "descricao": "criar soma", "pronto_quando": "2+3=5", "arquivos": ["src/a.py"]}],
             "comandos": {"preparar": "npm ci", "testar": "npm test"}, "tem_testes": True}

    def test_plano_mostra_o_que_sera_executado(self):
        self.preparar([ag("plano", produz="tarefas"), {"id": "ok", "checkpoint": "?", "depende": ["plano"]}],
                      {"plano": [{"dados": self.PLANO}]})
        self.executar()
        self.assertEqual(self.e.ler_dados("plano"), self.PLANO)
        doc = self.e.caminho_saida("plano").read_text()
        for trecho in ("doc plano 1", "Somar", "2+3=5", "src/a.py", "npm ci", "npm test"):
            self.assertIn(trecho, doc)
        self.assertIn('"tarefas"', self.chamadas("plano")[0]["args"][self.chamadas("plano")[0]["args"].index("--json-schema") + 1])

    def test_plano_incompleto_conta_como_falha(self):
        for ruim in ({"tarefas": []}, {"comandos": {"preparar": "", "testar": " "}}, {"tarefas": [{"titulo": "x"}]}):
            with self.subTest(ruim):
                self.assertNotEqual(self._plano_ruim(ruim), "")

    def _plano_ruim(self, ruim):
        self.importar_motor()
        self.assertEqual(self.definicao.plano_invalido(self.PLANO), "")
        return self.definicao.plano_invalido({**self.PLANO, **ruim})

    def test_veredito_de_quem_nao_revisa_e_ignorado(self):
        self.preparar([ag("a")], {"a": [{"dados": {"veredito": "reprovado"}}]})
        self.assertEqual(self.executar()["situacao"], "concluida")

    def processo(self):
        return subprocess.Popen([sys.executable, "-c",
            "import signal, sys; sys.path.insert(0, sys.argv[1]); from pathlib import Path\n"
            "signal.signal(signal.SIGINT, signal.default_int_handler)  # o shell o ignora em segundo plano\n"
            "import motor; from execucao import Execucao\n"
            "motor.executar(Execucao.abrir(Path(sys.argv[2])), print)",
            str(self.base / "motor"), str(self.e.pasta)], env=self.env, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)

    def esperar_chamada(self, passo):
        limite = time.time() + 10
        while not list((self.falso / "chamadas").glob(f"{passo}-*.json")):
            self.assertLess(time.time(), limite); time.sleep(0.02)
        time.sleep(0.1)

    def test_retomada_nao_refaz_concluidos(self):
        self.preparar([ag("a"), ag("b", "a")], {"b": [{"dormir": 2}, {}]})
        p = self.processo(); self.esperar_chamada("b")
        p.kill(); p.wait()
        self.assertEqual(self.executar()["situacao"], "concluida")
        self.assertEqual((self.contagem("a"), self.contagem("b")), (1, 2))

    def test_interromper_encerra_os_agentes(self):
        self.preparar([ag("a")], {"a": [{"dormir": 30}]})
        p = self.processo(); self.esperar_chamada("a")
        p.send_signal(signal.SIGINT); p.wait(10)
        with self.assertRaises(ProcessLookupError):
            os.kill(self.chamadas("a")[0]["pid"], 0)

    def test_squad_que_nao_constroi_dispensa_o_git(self):
        def sem_git(*a, **k):
            raise FileNotFoundError("git")
        self.preparar([ag("a")]); self.construcao.git = sem_git
        self.assertEqual(self.executar()["situacao"], "concluida")


if __name__ == "__main__":
    unittest.main()
