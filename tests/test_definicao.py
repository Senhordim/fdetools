import copy, json, sys, tempfile, unittest
from pathlib import Path
from apoio import PACOTE

sys.path.insert(0, str(PACOTE / "fdetools/motor"))
import definicao
from nucleo import Erro

VALIDA = {
    "nome": "Teste", "descricao": "d", "entrada": "?", "limite_usd": 5,
    "passos": [
        {"id": "a", "agente": "leitor"},
        {"id": "b", "agente": "leitor", "depende": ["a"]},
        {"id": "rev", "agente": "leitor", "depende": ["b"], "revisa": "b"},
        {"id": "ok", "checkpoint": "Aprova?", "depende": ["rev"], "publica": {"b": "b.md"}},
        {"id": "fim", "agente": "leitor", "depende": ["ok"]},
    ],
}


class TestDefinicao(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory(); self.addCleanup(tmp.cleanup)
        self.squad = Path(tmp.name) / "teste"; self.agentes = Path(tmp.name) / "agents"
        (self.squad / "passos").mkdir(parents=True); self.agentes.mkdir()
        (self.agentes / "leitor.md").write_text("x")
        for i in ("a", "b", "rev", "fim", "ok2"):
            (self.squad / f"passos/{i}.md").write_text("faça")
        self.d = copy.deepcopy(VALIDA)

    def carregar(self):
        (self.squad / "squad.json").write_text(json.dumps(self.d))
        return definicao.carregar(self.squad, self.agentes)

    def recusa(self, *trechos):
        with self.assertRaises(Erro) as c:
            self.carregar()
        for t in trechos:
            self.assertIn(t, str(c.exception))

    def test_padroes_sao_aplicados(self):
        d = self.carregar()
        self.assertEqual(d["codigo"], "opcional")
        self.assertEqual(d["passos"][0]["depende"], [])
        self.assertIs(d["passos"][0]["requer_codigo"], False)
        self.assertIsNone(d["passos"][0]["revisa"])
        self.assertIs(d["passos"][3]["aceita_resposta"], False)

    def test_dependentes_e_ancestrais_sao_transitivos(self):
        d = self.carregar()
        self.assertEqual(definicao.dependentes(d, "b"), {"rev", "ok", "fim"})
        self.assertEqual(definicao.ancestrais(d, "ok"), ["a", "b", "rev"])

    def test_dois_erros_aparecem_juntos(self):
        self.d["limite_usd"] = 0; self.d["passos"][0]["agente"] = "sumido"
        self.recusa("limite_usd", "sumido")

    def construcao(self):
        for i in ("plano", "fazer"):
            (self.squad / f"passos/{i}.md").write_text("faça")
        self.d["codigo"] = "obrigatorio"
        self.d["passos"] = [
            {"id": "plano", "agente": "leitor", "produz": "tarefas"},
            {"id": "ok", "checkpoint": "?", "depende": ["plano"]},
            {"id": "fazer", "agente": "leitor", "depende": ["ok"], "para_cada": "plano", "revisor": "leitor"},
        ]
        return self.d["passos"]

    def test_para_cada_valido(self):
        self.construcao()
        d = self.carregar()
        self.assertEqual((d["passos"][0]["produz"], d["passos"][2]["para_cada"]), ("tarefas", "plano"))
        self.assertIsNone(d["passos"][0]["para_cada"])

    def test_para_cada_exige_revisor_que_exista(self):
        self.construcao()[2].pop("revisor"); self.recusa("fazer", "revisor")
        self.construcao()[2]["revisor"] = "sumido"; self.recusa("fazer", "sumido")

    def test_para_cada_exige_passo_que_produz_tarefas(self):
        self.construcao()[0].pop("produz"); self.recusa("fazer", "produz")
        self.construcao()[2]["para_cada"] = "nada"; self.recusa("fazer", "nada")

    def test_para_cada_exige_aprovacao_do_plano(self):
        p = self.construcao(); p[1]["depende"] = []; p[2]["depende"] = ["ok", "plano"]
        self.recusa("fazer", "checkpoint")

    def test_so_um_para_cada_por_squad(self):
        passos = self.construcao(); passos.append({**passos[2], "id": "refazer", "depende": ["fazer"]})
        (self.squad / "passos/refazer.md").write_text("x"); self.recusa("fazer, refazer", "um só")

    def test_para_cada_exige_codigo(self):
        self.construcao(); self.d["codigo"] = "opcional"; self.recusa("obrigatorio")

    def test_produz_so_aceita_tarefas(self):
        self.construcao()[0]["produz"] = "bolo"; self.recusa("plano", "produz")

    def test_id_repetido(self):
        self.d["passos"][1]["id"] = "a"; self.recusa("a", "repetido")

    def test_id_invalido(self):
        for ruim in ("../x", "Á", "", 3, "anexos"):
            self.d["passos"][0]["id"] = ruim; self.recusa(str(ruim))

    def test_dependencia_inexistente(self):
        self.d["passos"][1]["depende"] = ["nada"]; self.recusa("b", "nada")

    def test_ciclo(self):
        self.d["passos"][0]["depende"] = ["fim"]; self.recusa("ciclo", "a", "fim")

    def test_agente_ausente(self):
        self.d["passos"][0]["agente"] = "sumido"; self.recusa("a", "sumido")

    def test_instrucao_ausente(self):
        (self.squad / "passos/a.md").unlink(); self.recusa("passos/a.md")

    def test_campo_desconhecido(self):
        self.d["passos"][0]["dependee"] = []; self.d["limit"] = 1; self.recusa("dependee", "limit")

    def test_passo_sem_agente_nem_checkpoint(self):
        del self.d["passos"][0]["agente"]; self.recusa("a", "agente", "checkpoint")

    def test_passo_com_os_dois(self):
        self.d["passos"][0]["checkpoint"] = "?"; self.recusa("a", "agente", "checkpoint")

    def test_revisa_passo_que_nao_e_dependencia_direta(self):
        self.d["passos"][2]["revisa"] = "a"; self.recusa("rev", "a")

    def test_revisa_checkpoint_ou_revisor(self):
        self.d["passos"][4]["revisa"] = "ok"; self.recusa("fim", "ok")
        self.d["passos"][4].update(depende=["rev"], revisa="rev"); self.recusa("fim", "rev")

    def test_dois_revisores_do_mesmo_passo(self):
        self.d["passos"][4].update(depende=["b"], revisa="b"); self.recusa("fim", "b")

    def test_publica_passo_que_nao_e_ancestral(self):
        self.d["passos"][3]["publica"] = {"fim": "x.md"}; self.recusa("ok", "fim")

    def test_publica_nome_com_barra(self):
        for ruim in ("../x.md", "a/b.md", "x.sh", ".md"):
            self.d["passos"][3]["publica"] = {"b": ruim}; self.recusa("ok", ruim)

    def test_tipos_errados_viram_erro(self):
        self.d["passos"][1]["depende"] = "a"; self.recusa("b", "depende")
        self.d["passos"] = ["x"]; self.recusa("passo")
        self.d["passos"] = 3; self.recusa("passos")

    def test_codigo_invalido(self):
        self.d["codigo"] = "sim"; self.recusa("codigo", "obrigatorio")

    def test_sem_passos(self):
        self.d["passos"] = []; self.recusa("passos")

    def test_json_malformado(self):
        (self.squad / "squad.json").write_text('{\n  "nome": "x",\n  oi\n}')
        with self.assertRaisesRegex(Erro, "linha 3"):
            definicao.carregar(self.squad, self.agentes)

    def test_squad_inexistente(self):
        with self.assertRaisesRegex(Erro, "nada"):
            definicao.carregar(self.squad.parent / "nada", self.agentes)


if __name__ == "__main__":
    unittest.main()
