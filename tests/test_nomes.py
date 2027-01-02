"""Os comandos em inglês e os nomes antigos, que continuam valendo no terminal."""
import json, shutil, subprocess, sys, unittest
from apoio import ComWorkspace

INV, REV = "fde-investigador", "fde-revisor"
PASSOS = [{"id": "a", "agente": INV}, {"id": "b", "agente": INV},
          {"id": "c", "checkpoint": "Aprovar?", "depende": ["a", "b"], "aceita_resposta": True}, {"id": "d", "agente": INV, "depende": ["c"]}]
ANTIGOS = ("resumo", "acao", "decisao", "sessao", "rodar", "lista", "validar", "aprovar", "rejeitar", "continuar", "cancelar", "feita",
           "--anexo", "--limite", "--resposta", "--motivo", "--orientacao", "--passo", "--mascarar", "--aceitar-sensiveis",
           "--dono", "--prazo", "--quem", "--origem", "--hoje", "--porta", "--sem-abrir")


class TestNomes(ComWorkspace):
    def setUp(self):
        super().setUp()
        self.claude_falso(); self.squad("t", PASSOS)

    def estado(self):
        return json.loads(next((self.base / "execucoes").glob("*/estado.json")).read_text())

    def test_projeto_em_ingles(self):
        self.assertIn("A-001", self.fde("action", "add", "ligar", "--owner", "Ana", "--due", "2027-01-15", "--source", "x.md"))
        s = self.fde("summary", "--today", "2027-01-15")
        for trecho in ("HOJE", "[Ana] ligar", "origem: x.md"):
            self.assertIn(trecho, s)
        self.assertIn("ligar", self.fde("action", "list")); self.assertIn("ligar", self.fde("session"))
        self.fde("action", "done", "a-001"); self.assertNotIn("ligar", self.fde("action", "list"))
        self.fde("decision", "Usar X", "--reason", "barato", "--by", "Bia", "--source", "y.md")
        texto = (self.registros / "decisoes.md").read_text()
        for trecho in ("Usar X", "barato", "Bia", "y.md"):
            self.assertIn(trecho, texto)

    def fluxo(self, rodar, anexo, limite, rejeitar, motivo, passo, continuar, aprovar, resposta, cancelar):
        log = self.raiz / "app.log"; log.write_text("x")
        self.fde("squad", rodar, "t", "pedido", anexo, str(log), limite, "3")
        self.assertEqual(self.estado()["limite_usd"], 3); self.assertIn("anexos/app.log", self.chamadas("a")[0]["pedido"])
        self.fde("squad", rejeitar, motivo, "PIOR", passo, "b"); self.fde("squad", continuar, limite, "4")
        self.assertIn("PIOR", self.chamadas("b")[1]["pedido"])
        self.fde("squad", aprovar, resposta, "SIM")
        self.assertIn("SIM", next((self.base / "execucoes").glob("*/c/v1.md")).read_text())
        self.fde("squad", cancelar); self.assertEqual(self.estado()["situacao"], "cancelada")

    def test_squad_em_ingles(self):
        self.fluxo("run", "--attach", "--limit", "reject", "--reason", "--step", "continue", "approve", "--answer", "cancel")

    def test_squad_com_os_nomes_antigos(self):
        self.fluxo("rodar", "--anexo", "--limite", "rejeitar", "--motivo", "--passo", "continuar", "aprovar", "--resposta", "cancelar")

    def test_opcao_antiga_com_igual(self):
        self.fde("acao", "add", "x", "--dono=Ana", "--prazo=2027-01-15")
        self.assertIn("[Ana] x", self.fde("resumo"))

    def test_o_texto_da_pessoa_nao_e_trocado(self):
        self.fde("action", "add", "resumo"); self.fde("action", "add", "rodar", "--owner", "aprovar")
        self.fde("decision", "--", "--motivo")
        s = self.fde("summary")
        self.assertIn("[eu] resumo", s); self.assertIn("[aprovar] rodar", s)
        self.assertIn("--motivo", (self.registros / "decisoes.md").read_text())
        self.fde("squad", "run", "t", "lista")
        self.assertEqual(self.estado()["entrada"], "lista")

    def test_texto_que_parece_opcao_de_outro_comando(self):
        self.fde("acao", "add", "--motivo=foo bar"); self.fde("acao", "add", "nota", "--origem", "--quem=Ana e Bia")
        s = self.fde("resumo")
        self.assertIn("--motivo=foo bar", s); self.assertIn("--quem=Ana e Bia", s)
        self.fde("squad", "rodar", "t", "--motivo=algo com espaco")
        self.assertEqual(self.estado()["entrada"], "--motivo=algo com espaco")

    def test_opcao_cortada_nao_vai_para_o_campo_errado(self):
        r = subprocess.run([sys.executable, str(self.base / "motor/fde.py"), "action", "add", "t", "--o", "reuniao"], capture_output=True, env=self.env)
        self.assertEqual(r.returncode, 2)

    def test_mascarar_e_aceitar(self):
        cpf = "529.982.247-25"
        recusa = self.fde("squad", "run", "t", cpf, ok=False)
        self.assertIn("--mask", recusa); self.assertIn("--accept-sensitive", recusa)
        for opcao, texto in (("--mask", "[CPF-1]"), ("--mascarar", "[CPF-1]"), ("--accept-sensitive", cpf), ("--aceitar-sensiveis", cpf)):
            self.fde("squad", "run", "t", cpf, opcao)
            self.assertEqual(self.estado()["entrada"], texto)
            shutil.rmtree(self.base / "execucoes")

    def test_opcao_cortada_nao_vale_em_squads(self):  # a trava procura o nome inteiro
        for opcao in ("--accept", "--accept-sens", "--aceitar"):
            r = subprocess.run([sys.executable, str(self.base / "motor/fde.py"), "squad", "run", "t", "x", opcao], capture_output=True, env=self.env)
            self.assertEqual(r.returncode, 2, opcao)

    def ajuda(self, *args):
        r = subprocess.run([sys.executable, str(self.base / "motor/fde.py"), *args, "--help"], capture_output=True, text=True, env=self.env)
        self.assertEqual(r.returncode, 0, r.stderr)
        return r.stdout

    def test_a_ajuda_so_mostra_os_nomes_novos(self):
        telas = [(), ("summary",), ("board",), ("decision",), ("action",), ("action", "add"), ("squad",),
                 *(("squad", c) for c in ("list", "run", "validate", "status", "approve", "reject", "continue", "cancel"))]
        for tela in telas:
            palavras = self.ajuda(*tela).replace(",", " ").replace("{", " ").replace("}", " ").replace("[", " ").replace("]", " ").split()
            # A descrição em português pode usar palavras como "resumo"; nome de comando é o que começa a linha ou vem entre chaves.
            comandos = [l.split()[0] for l in self.ajuda(*tela).splitlines() if l.startswith("    ") and l.split()]
            for antigo in ANTIGOS:
                self.assertNotIn(antigo, palavras if antigo.startswith("--") else comandos, (tela, antigo))

    def test_squads_antigas_pelo_nome(self):
        for antigo, novo in (("incidente", "incident"), ("construcao", "build"), ("entrega", "delivery")):
            self.assertIn(novo, self.fde("squad", "validar", antigo))

    def test_squad_antiga_da_pessoa_tem_preferencia(self):
        self.squad("entrega", PASSOS)
        self.assertIn("'entrega'", self.fde("squad", "validate", "entrega"))


class TestTrava(ComWorkspace):
    def test_decisoes_pedem_confirmacao_nos_dois_idiomas(self):
        for c in ("approve", "reject --reason x", "aprovar", "rejeitar --motivo x", "run t x --accept-sensitive", "rodar t x --aceitar-sensiveis",
                  "continue \"--accept-sensitive\"", "approve e1 --answer -"):
            for programa in (".fdetools/fde", "python3 .fdetools/motor/fde.py", "cd /x && '/a b/.fdetools/fde'"):
                self.assertEqual(self.guarda("Bash", command=f"{programa} squad {c}"), "ask", c)
        for c in ("status", "run t 'pedido' --mask", "continue --limit 9"):
            self.assertIsNone(self.guarda("Bash", command=f".fdetools/fde squad {c}"), c)

    def test_agente_nao_comanda_squads(self):
        self.env["FDE_AGENTE"] = "1"
        self.assertEqual(self.guarda("Bash", command=".fdetools/fde squad run t p"), "deny")


if __name__ == "__main__":
    unittest.main()
