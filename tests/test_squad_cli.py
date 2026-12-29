import json, os, shutil, signal, subprocess, sys, time, unittest
from apoio import ComWorkspace

INV, REV = "fde-investigador", "fde-revisor"
PASSOS = [
    {"id": "escopo", "agente": INV},
    {"id": "rev", "agente": REV, "depende": ["escopo"], "revisa": "escopo"},
    {"id": "ok", "checkpoint": "Aprovar o escopo?", "depende": ["rev"], "aceita_resposta": True, "publica": {"escopo": "escopo.md"}},
    {"id": "fim", "agente": INV, "depende": ["ok"]},
]
REPROVA = {"dados": {"veredito": "reprovado", "motivos": ["MOTIVO-REVISOR"]}}


class TestSquadCli(ComWorkspace):
    def setUp(self):
        super().setUp()
        self.claude_falso(); self.squad("t", PASSOS)

    def s(self, *args, **k):
        return self.fde("squad", *args, **k)

    def pasta(self, n=0):
        return sorted((self.base / "execucoes").iterdir())[n]

    def estado(self, n=0):
        return json.loads((self.pasta(n) / "estado.json").read_text())

    def test_fluxo_completo(self):
        saida = self.s("rodar", "t", "pedido")
        self.assertIn("Aprovar o escopo?", saida)
        self.assertIn(str(self.pasta() / "escopo/v1.md"), saida)
        self.assertIn(str(self.pasta() / "rev/v1.md"), saida)
        self.s("aprovar", "--resposta", "RESPOSTA DA PESSOA")
        saida = self.s("continuar")
        self.assertEqual(self.estado()["situacao"], "concluida")
        self.assertEqual((self.registros / "documentos/escopo.md").read_text(), "doc escopo 1\n")
        self.assertIn("US$ 0.03", saida)
        resposta = self.pasta() / "ok/v1.md"
        self.assertEqual(resposta.read_text(), "RESPOSTA DA PESSOA\n")
        self.assertIn(str(resposta), self.chamadas("fim")[0]["pedido"])

    def test_aprovar_so_registra(self):
        self.s("rodar", "t", "p")
        self.assertIn("squad continuar", self.s("aprovar"))
        self.assertEqual(len(self.chamadas("fim")), 0)

    def test_aprovar_duas_vezes_e_recusado(self):
        self.s("rodar", "t", "p"); self.s("aprovar")
        self.assertIn("continuar", self.s("aprovar", ok=False))

    def test_checkpoint_sem_resposta_recusa_resposta(self):
        self.squad("u", [{"id": "a", "agente": INV}, {"id": "c", "checkpoint": "?", "depende": ["a"]}])
        self.s("rodar", "u", "p")
        self.assertIn("rejeitar", self.s("aprovar", "--resposta", "x", ok=False))

    def test_rejeitar_refaz_o_revisado_e_zera_voltas(self):
        self.roteiro({"rev": [REPROVA, {}]})
        self.s("rodar", "t", "p")
        self.assertEqual(self.estado()["passos"]["escopo"]["voltas"], 1)
        self.s("rejeitar", "--motivo", "QUERO DIFERENTE")
        self.assertEqual(self.estado()["passos"]["escopo"]["voltas"], 0)
        self.assertIn("Aprovar o escopo?", self.s("continuar"))
        self.assertIn("QUERO DIFERENTE", self.chamadas("escopo")[2]["pedido"])
        self.assertEqual(self.estado()["passos"]["escopo"]["versao"], 3)

    def test_rejeitar_com_varios_candidatos_exige_passo(self):
        self.squad("u", [{"id": "a", "agente": INV}, {"id": "b", "agente": INV}, {"id": "cod", "agente": INV, "requer_codigo": True},
                         {"id": "c", "checkpoint": "?", "depende": ["a", "b", "cod"]}])
        self.s("rodar", "u", "p")
        saida = self.s("rejeitar", "--motivo", "x", ok=False)
        self.assertIn("a, b", saida); self.assertNotIn("cod", saida)
        self.s("rejeitar", "--motivo", "x", "--passo", "b"); self.s("continuar")
        self.assertEqual((len(self.chamadas("a")), len(self.chamadas("b"))), (1, 2))

    def test_rejeitar_sem_candidato(self):
        self.squad("u", [{"id": "c", "checkpoint": "?"}])
        self.s("rodar", "u", "p")
        self.assertIn("nenhum passo", self.s("rejeitar", "--motivo", "x", ok=False))

    def test_aprovar_revisao_esgotada_guarda_ressalva(self):
        self.roteiro({"rev": [REPROVA]})
        self.assertIn("MOTIVO-REVISOR", self.s("rodar", "t", "p"))
        self.s("aprovar")
        self.assertIn("MOTIVO-REVISOR", self.estado()["passos"]["rev"]["ressalva"])
        self.assertIn("Aprovar o escopo?", self.s("continuar"))
        self.assertEqual(len(self.chamadas("rev")), 3)

    def test_rejeitar_revisao_esgotada_da_nova_rodada(self):
        self.roteiro({"rev": [REPROVA, REPROVA, REPROVA, {}]})
        self.s("rodar", "t", "p"); self.s("rejeitar", "--motivo", "MEU MOTIVO")
        self.assertIn("Aprovar o escopo?", self.s("continuar"))
        pedido = self.chamadas("escopo")[3]["pedido"]
        self.assertIn("MEU MOTIVO", pedido); self.assertIn("MOTIVO-REVISOR", pedido)

    def test_aprovar_rascunho_editado_avisa_e_publica_a_edicao(self):
        self.s("rodar", "t", "p")
        (self.pasta() / "escopo/v1.md").write_text("EDITADO\n")
        self.assertIn("mudou depois da revisão", self.s("aprovar"))
        self.assertEqual((self.registros / "documentos/escopo.md").read_text(), "EDITADO\n")
        self.assertTrue(self.estado()["passos"]["escopo"]["editado"])

    def test_aprovar_rascunho_apagado_e_recusado(self):
        self.s("rodar", "t", "p"); (self.pasta() / "escopo/v1.md").unlink()
        self.assertIn("escopo/v1.md", self.s("aprovar", ok=False))

    def test_continuar_custo_exige_limite_maior(self):
        self.roteiro({"escopo": [{"custo": 2}]})
        self.assertIn("--limite", self.s("rodar", "t", "p", "--limite", "1"))
        self.assertIn("--limite", self.s("continuar", ok=False))
        self.s("continuar", "--limite", "2", ok=False)
        self.assertIn("Aprovar o escopo?", self.s("continuar", "--limite", "9"))

    def test_limite_invalido(self):
        for ruim in ("0", "-1", "nan", "x"):
            self.assertIn("limite", self.s("rodar", "t", "p", "--limite", ruim, ok=False))

    def test_continuar_em_checkpoint_nao_avanca(self):
        self.s("rodar", "t", "p")
        self.assertIn("Aprovar o escopo?", self.s("continuar"))
        self.assertEqual(len(self.chamadas("fim")), 0)

    def test_falha_mostra_como_retomar(self):
        self.roteiro({"escopo": [{"is_error": True, "result": "Please run /login"}]})
        saida = self.s("rodar", "t", "p")
        self.assertIn("/login", saida); self.assertIn("squad continuar", saida)

    def test_varias_pendentes_exigem_escolha(self):
        self.s("rodar", "t", "p"); self.s("rodar", "t", "q")
        saida = self.s("aprovar", ok=False)
        self.assertIn(self.pasta(0).name, saida); self.assertIn(self.pasta(1).name, saida)
        self.s("aprovar", self.pasta(1).name)
        self.assertEqual(self.estado(0)["pausa"]["tipo"], "checkpoint")
        self.assertIsNone(self.estado(1)["pausa"])

    def test_execucao_inexistente_ou_com_barra(self):
        for ruim in ("nada", "../registros"):
            self.assertIn("não encontrada", self.s("status", ruim, ok=False))
        self.assertIn("Nenhuma execução", self.s("continuar", ok=False))

    def test_codigo_obrigatorio_em_pasta_vazia_e_recusado(self):
        self.squad("u", [{"id": "a", "agente": INV}], codigo="obrigatorio")
        self.assertIn("código", self.s("rodar", "u", "p", ok=False))
        (self.raiz / "a.py").write_text("x")
        self.s("rodar", "u", "p")

    def test_entrada_vazia_mostra_a_pergunta(self):
        self.squad("u", [{"id": "a", "agente": INV}], entrada="Qual foi o pedido?")
        self.assertIn("Qual foi o pedido?", self.s("rodar", "u", " ", ok=False))

    def test_cancelada_nao_continua(self):
        self.s("rodar", "t", "p"); self.s("cancelar")
        self.assertIn("cancelada", self.s("continuar", self.pasta().name, ok=False))

    def test_status_mostra_passos_custo_e_proxima_decisao(self):
        self.s("rodar", "t", "p"); s = self.s("status")
        for trecho in ("escopo", "resumo escopo", "US$ 0.02", "Aprovar o escopo?", "fim"):
            self.assertIn(trecho, s)

    def test_lista_e_validar(self):
        self.squad("ruim", [{"id": "a", "agente": "sumido"}])
        s = self.s("lista")
        self.assertIn("t", s); self.assertIn("ruim", s)
        self.assertIn("válida", self.s("validar", "t"))
        self.assertIn("sumido", self.s("validar", "ruim", ok=False))
        self.assertIn("não existe", self.s("rodar", "../t", "p", ok=False))

    def test_anexo_entra_no_pedido(self):
        log = self.raiz / "app.log"; log.write_text("x")
        self.s("rodar", "t", "p", "--anexo", str(log))
        self.assertIn("anexos/app.log", self.chamadas("escopo")[0]["pedido"])
        self.s("aprovar", "--anexo", str(log)); self.s("continuar")
        self.assertIn("anexos/app-2.log", self.chamadas("fim")[0]["pedido"])

    def test_sinais_interrompem_e_ensinam_a_retomar(self):
        for sinal in (signal.SIGTERM, signal.SIGHUP):  # SIGHUP: a pessoa fechou o terminal
            with self.subTest(sinal):
                self.interromper(sinal)

    def interromper(self, sinal):
        shutil.rmtree(self.falso / "chamadas", ignore_errors=True)
        self.roteiro({"escopo": [{"dormir": 30}, {}]})
        p = subprocess.Popen([sys.executable, str(self.base / "motor/fde.py"), "squad", "rodar", "t", "p"],
                             env=self.env, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
        limite = time.time() + 10
        while not list((self.falso / "chamadas").glob("escopo-*")) and time.time() < limite:
            time.sleep(0.02)
        p.send_signal(sinal); saida = p.communicate(timeout=10)[0]
        self.assertEqual(p.returncode, 130)
        self.assertIn("squad continuar", saida); self.assertNotIn("Traceback", saida)
        with self.assertRaises(ProcessLookupError):
            os.kill(self.chamadas("escopo")[0]["pid"], 0)
        self.assertIn("Aprovar o escopo?", self.s("continuar"))
        self.s("cancelar")

    def test_passo_pulado_nao_trava_revisor_nem_publicacao(self):
        self.squad("u", [{"id": "a", "agente": INV, "requer_codigo": True},
                         {"id": "r", "agente": REV, "depende": ["a"], "revisa": "a"},
                         {"id": "c", "checkpoint": "?", "depende": ["r"], "publica": {"a": "a.md"}}])
        self.s("rodar", "u", "p")
        self.assertEqual(self.chamadas("r"), [])
        self.assertIn("foi pulado", self.s("aprovar"))
        self.s("continuar")
        self.assertEqual(self.estado()["situacao"], "concluida")

    def test_plano_editado_a_mao_nao_e_aprovado(self):
        plano = {"tarefas": [{"titulo": "T", "descricao": "d", "pronto_quando": "p", "arquivos": []}],
                 "comandos": {"preparar": "", "testar": "true"}, "tem_testes": True}
        self.squad("u", [{"id": "a", "agente": INV, "produz": "tarefas"}, {"id": "c", "checkpoint": "?", "depende": ["a"]}])
        self.roteiro({"a": [{"dados": plano}]})
        self.s("rodar", "u", "p")
        doc = self.pasta() / "a/v1.md"; doc.write_text(doc.read_text() + "mudei")
        self.assertIn("rejeitar", self.s("aprovar", ok=False))

    def test_texto_pela_entrada_padrao(self):
        texto = "custa $HOME `x` \"y\" 'z'\nlinha 2"
        self.s("rodar", "t", "-", entrada=texto)
        self.assertIn(texto, self.chamadas("escopo")[0]["pedido"])
        self.s("rejeitar", "--motivo", "-", entrada=texto); self.s("continuar")
        self.assertIn(texto, self.chamadas("escopo")[1]["pedido"])
        self.s("aprovar", "--resposta", "-", entrada=texto); self.s("continuar")
        self.assertIn(texto, (self.pasta() / "ok/v1.md").read_text())


if __name__ == "__main__":
    unittest.main()
