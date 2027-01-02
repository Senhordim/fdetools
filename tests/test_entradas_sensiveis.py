import json, unittest
from apoio import ComWorkspace
from exemplos import AWS, CPF, CPF2

INV = "fde-investigador"
PASSOS = [{"id": "a", "agente": INV}, {"id": "ok", "checkpoint": "Ok?", "depende": ["a"], "aceita_resposta": True},
          {"id": "b", "agente": INV, "depende": ["ok"]}]


class TestEntradas(ComWorkspace):
    def setUp(self):
        super().setUp()
        self.claude_falso(); self.squad("t", PASSOS)
        self.log = self.raiz / "app.log"
        self.original = f"inicio\ncliente {CPF} chave {AWS}\ncpf={CPF2} {CPF}\n".encode()
        self.log.write_bytes(self.original)

    def s(self, *args, **k):
        saida = self.fde("squad", *args, **k)
        for valor in (AWS, CPF, CPF2):
            self.assertNotIn(valor, saida)
        return saida

    @property
    def execucoes(self):
        return list((self.base / "execucoes").glob("2*"))

    def estado(self):
        return json.loads((self.execucoes[0] / "estado.json").read_text())

    def gravado(self):
        return "\n".join(p.read_text() for p in self.execucoes[0].rglob("*") if p.is_file())

    def test_anexo_com_dados_para_antes_de_gravar_ou_gastar(self):
        s = self.s("rodar", "t", "p", "--anexo", str(self.log), ok=False)
        for parte in ("nada foi enviado", "app.log, linha 2: chave da AWS", "app.log, linhas 2 e 3: CPF", "--mascarar", "--aceitar-sensiveis"):
            self.assertIn(parte, s)
        self.assertEqual((self.execucoes, self.chamadas()), ([], {}))

    def test_pedido_com_dados_para(self):
        self.assertIn("pedido, linha 2: CPF", self.s("rodar", "t", "-", ok=False, entrada=f"veja\no {CPF}"))
        self.assertEqual(self.execucoes, [])

    def test_mascarar_grava_marcadores_iguais_no_pedido_e_no_anexo(self):
        s = self.s("rodar", "t", f"O cliente {CPF2} reclamou", "--anexo", str(self.log), "--mascarar")
        self.assertIn("marcadores", s)
        self.assertEqual(self.estado()["entrada"], "O cliente [CPF-1] reclamou")
        self.assertEqual((self.execucoes[0] / "anexos/app.log").read_text(),
                         "inicio\ncliente [CPF-2] chave [CHAVE-1]\ncpf=[CPF-1] [CPF-2]\n")
        self.assertEqual(self.log.read_bytes(), self.original)
        self.assertNotIn(CPF, self.gravado() + json.dumps(self.chamadas()))

    def test_aceitar_envia_como_esta_e_registra_sem_valores(self):
        self.s("rodar", "t", "p", "--anexo", str(self.log), "--aceitar-sensiveis")
        self.assertEqual((self.execucoes[0] / "anexos/app.log").read_bytes(), self.original)
        aceitos = self.estado()["sensiveis_aceitos"]
        self.assertEqual([a["onde"] for a in aceitos], ["app.log"])
        self.assertEqual(aceitos[0]["tipos"], {"chave da AWS": 1, "CPF": 3})
        self.assertNotIn(CPF, json.dumps(self.estado()))

    def test_anexo_que_nao_e_texto_passa_com_aviso(self):
        pdf = self.raiz / "a.pdf"; pdf.write_bytes(b"%PDF-1.7 \xff" + CPF.encode())
        for extra in ([], ["--mascarar"]):
            self.assertIn("a.pdf: não conferido", self.s("rodar", "t", "p", "--anexo", str(pdf), *extra))
        self.assertEqual((self.execucoes[0] / "anexos/a.pdf").read_bytes(), pdf.read_bytes())

    def test_anexo_fora_de_utf8_e_conferido_e_preservado(self):
        self.log.write_bytes(f"ação {CPF}\r\n".encode("latin-1"))
        self.s("rodar", "t", "p", "--anexo", str(self.log), ok=False)
        self.s("rodar", "t", "p", "--anexo", str(self.log), "--mascarar")
        self.assertEqual((self.execucoes[0] / "anexos/app.log").read_bytes(), "ação [CPF-1]\r\n".encode("latin-1"))

    def test_nome_do_anexo_tambem_e_conferido(self):
        ruim = self.raiz / f"ficha {CPF}.txt"; ruim.write_text(f"cliente {CPF2}")
        s = self.s("rodar", "t", "p", "--anexo", str(ruim), ok=False)
        self.assertIn("nome do anexo 1", s)
        self.s("rodar", "t", "p", "--anexo", str(ruim), "--mascarar")
        self.assertEqual([p.name for p in (self.execucoes[0] / "anexos").iterdir()], ["ficha [CPF-1].txt"])

    def test_resposta_motivo_e_anexo_da_decisao(self):
        self.s("rodar", "t", "p")
        antes = self.estado()
        self.assertIn("resposta", self.s("aprovar", "--resposta", f"é o {CPF}", ok=False))
        self.assertIn("app.log", self.s("aprovar", "--anexo", str(self.log), ok=False))
        self.assertIn("motivo", self.s("rejeitar", "--motivo", f"faltou {CPF}", ok=False))
        self.assertEqual(self.estado(), antes)
        self.s("rejeitar", "--motivo", f"faltou {CPF}", "--mascarar")
        self.assertIn("faltou [CPF-1]", self.estado()["passos"]["a"]["critica"])
        self.s("continuar"); self.s("aprovar", "--resposta", f"é o {CPF}", "--mascarar"); self.s("continuar")
        self.assertIn("[CPF-2]", (self.execucoes[0] / "ok/v1.md").read_text())
        self.assertNotIn(CPF, self.gravado())

    def test_marcadores_de_outro_comando_nao_se_confundem(self):
        self.s("rodar", "t", f"cliente {CPF}", "--mascarar")
        self.s("aprovar", "--resposta", f"agora é {CPF2}", "--mascarar")
        self.assertNotIn("[CPF-1]", (self.execucoes[0] / "ok/v1.md").read_text())

    def test_escolhas_opostas_ou_abreviadas_sao_recusadas(self):
        import subprocess, sys
        for args in (["--mascarar", "--aceitar-sensiveis"], ["--aceitar"]):
            r = subprocess.run([sys.executable, str(self.base / "motor/fde.py"), "squad", "rodar", "t", "p", *args],
                               capture_output=True, text=True, env=self.env)
            self.assertEqual(r.returncode, 2, args)

    def test_conversa_pede_confirmacao_para_aceitar(self):
        for c in (".fdetools/fde squad rodar t - --anexo a.log --aceitar-sensiveis", ".fdetools/fde squad continuar --aceitar-sensiveis"):
            self.assertEqual(self.guarda("Bash", command=c), "ask", c)
        self.assertIsNone(self.guarda("Bash", command=".fdetools/fde squad rodar t - --mascarar"))

    def test_resumo_e_pendencia_de_agente_saem_sem_os_valores(self):
        self.roteiro({"a": [{"dados": {"resumo": f"cliente {CPF}", "pendencias": [f"revogar {AWS}"]}}]})
        s = self.s("rodar", "t", "p") + self.s("status")
        self.assertIn("revogar [CHAVE-1]", s); self.assertIn("cliente [CPF-1]", s)
        self.assertNotIn(AWS, json.dumps(self.estado())); self.assertNotIn(CPF, json.dumps(self.estado()))

    def test_anexo_inexistente_nao_repete_o_valor_do_nome(self):
        self.assertIn("não encontrado", self.s("rodar", "t", "p", "--anexo", f"/x/ficha {CPF}.txt", ok=False))

    def test_documento_a_aprovar_com_dado_gera_aviso(self):
        self.roteiro({"a": [{"dados": {"documento": f"# Doc\n\ncliente {CPF}"}}]})
        self.assertIn("atenção: v1.md, linha 3: CPF", self.s("rodar", "t", "p"))


if __name__ == "__main__":
    unittest.main()
