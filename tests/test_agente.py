import os, time, unittest
from unittest import mock
from apoio import ComWorkspace

REV = "fde-revisor"
PASSOS = [
    {"id": "antes", "agente": "fde-investigador"},
    {"id": "escopo", "agente": "fde-investigador", "depende": ["antes"]},
    {"id": "rev", "agente": REV, "depende": ["escopo"], "revisa": "escopo"},
]


class TestAgente(ComWorkspace):
    def setUp(self):
        super().setUp()
        self.claude_falso(); self.squad("t", PASSOS)
        self.importar_motor()

    def chamar(self, passo="escopo", e=None, **k):
        e = e or self.criar_execucao()
        return self.agente.chamar(e, self.definicao.passo(e.definicao, passo), **k)

    def test_entrada_dificil_chega_intacta(self):
        entrada = "aspas \" ' `x` $HOME ção\nlinha 2 " + "é" * 200_000
        r = self.chamar(e=self.criar_execucao(entrada=entrada))
        self.assertTrue(r.ok, r.erro)
        self.assertIn(entrada, self.chamadas("escopo")[0]["pedido"])

    def test_resultado_traz_dados_custo_e_sessao(self):
        r = self.chamar()
        self.assertEqual((r.dados["documento"], r.custo_usd, r.session_id), ("doc escopo 1", 0.01, "s-escopo-1"))

    def test_pedido_traz_caminhos_dos_ancestrais_e_registros(self):
        log = self.raiz / "app.log"; log.write_text("x")
        e = self.criar_execucao(anexos=[str(log)])
        saida = e.gravar_saida("antes", "TEXTO-DA-SAIDA"); e.passo("antes")["situacao"] = "concluido"
        self.chamar(e=e)
        pedido = self.chamadas("escopo")[0]["pedido"]
        for trecho in ("INSTRUCAO escopo", "Nada sai sem aprovação", "no máximo cinco", str(saida), str(e.pasta / "anexos/app.log"),
                       str(self.raiz), str(self.registros / "projeto.md"), str(self.registros / "decisoes.md"),
                       str(self.registros / "acoes.md"), str(self.registros / "reunioes")):
            self.assertIn(trecho, pedido)
        self.assertNotIn("TEXTO-DA-SAIDA", pedido)

    def test_instrucao_editada_depois_nao_afeta_a_execucao(self):
        e = self.criar_execucao()
        (self.base / "squads/t/passos/escopo.md").write_text("OUTRA")
        self.chamar(e=e)
        self.assertIn("INSTRUCAO escopo", self.chamadas("escopo")[0]["pedido"])

    def test_nova_rodada_traz_critica_e_versao_anterior(self):
        e = self.criar_execucao(); anterior = e.gravar_saida("escopo", "v1")
        e.passo("escopo")["critica"] = "faltou a métrica"
        self.chamar(e=e)
        pedido = self.chamadas("escopo")[0]["pedido"]
        self.assertIn("faltou a métrica", pedido); self.assertIn(str(anterior), pedido)

    def test_revisor_recebe_o_alvo_e_responde_veredito(self):
        e = self.criar_execucao(); alvo = e.gravar_saida("escopo", "v1"); e.passo("escopo")["situacao"] = "concluido"
        r = self.chamar("rev", e=e)
        self.assertEqual(r.dados["veredito"], "aprovado")
        pedido = self.chamadas("rev")[0]["pedido"]
        self.assertIn(str(alvo), pedido); self.assertIn("Reprove só", pedido)

    def test_marca_de_agente_e_configuracao_local(self):
        self.chamar()
        c = self.chamadas("escopo")[0]
        self.assertEqual((c["env"]["FDE_AGENTE"], c["env"]["FDE_PASSO"]), ("1", "escopo"))
        self.assertEqual(c["cwd"], str(self.raiz))
        a = c["args"]
        self.assertEqual(a[a.index("--setting-sources") + 1], "project,local")
        self.assertEqual(a[a.index("--agent") + 1], "fde-investigador")
        self.assertIn("Read(**/.env)", a)

    def test_falhas_viram_resultado(self):
        casos = {
            "código": {"codigo": 1}, "resposta": {"bruto": "não é json"},
            "Please run /login": {"is_error": True, "result": "Please run /login"},
            "vazio": {"dados": {"documento": "  "}}, "incompleta": {"dados": {"resumo": None}},
        }
        for trecho, resposta in casos.items():
            with self.subTest(trecho):
                self.roteiro({"escopo": [resposta]})
                r = self.chamar()
                self.assertFalse(r.ok); self.assertIn(trecho, r.erro)

    def test_custo_de_falha_e_preservado(self):
        self.roteiro({"escopo": [{"codigo": 1, "custo": 0.7}]})
        self.assertEqual(self.chamar().custo_usd, 0.7)

    def test_claude_ausente(self):
        with mock.patch.dict(os.environ, {"PATH": "/nada"}):
            r = self.chamar()
        self.assertFalse(r.ok); self.assertIn("Claude Code não encontrado", r.erro)

    def test_tempo_esgotado_encerra_os_filhos(self):
        self.roteiro({"escopo": [{"dormir": 30}]})
        inicio = time.time()
        r = self.chamar(timeout=1.5)
        self.assertLess(time.time() - inicio, 10)
        self.assertFalse(r.ok); self.assertIn("tempo", r.erro)
        with self.assertRaises(ProcessLookupError):
            os.kill(self.chamadas("escopo")[0]["pid"], 0)

    def test_inicio_de_sessao_fica_mudo_para_agentes(self):
        self.env["FDE_AGENTE"] = "1"
        self.assertEqual(self.fde("sessao"), "")


if __name__ == "__main__":
    unittest.main()
