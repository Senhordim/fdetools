import re, unittest
from apoio import PACOTE, ComWorkspace

SQUADS = PACOTE / "fdetools/squads"
AGENTES = PACOTE / "claude/agents"


class TestSquadsProntas(ComWorkspace):
    def test_squads_prontas_sao_validas(self):
        for p in SQUADS.iterdir():
            self.fde("squad", "validar", p.name)

    def test_agentes_sao_somente_leitura(self):
        for a in AGENTES.glob("*.md"):
            self.assertRegex(a.read_text(), re.compile(r"^tools: Read, Grep, Glob$", re.M), a.name)
            self.assertIn(f"\nname: {a.stem}\n", a.read_text())

    def test_nao_sobra_instrucao_sem_passo(self):
        self.importar_motor()
        for p in SQUADS.iterdir():
            d = self.definicao.carregar(p, AGENTES)
            self.assertEqual({x.stem for x in (p / "passos").iterdir()},
                             {x["id"] for x in d["passos"] if "agente" in x}, p.name)

    def carregar(self, slug):
        self.importar_motor()
        return self.definicao.carregar(SQUADS / slug, AGENTES)

    def test_discovery(self):
        d = self.carregar("discovery")
        self.assertEqual(d["limite_usd"], 5)
        self.assertEqual([p["id"] for p in d["passos"] if "checkpoint" in p],
                         ["lacunas", "aprovar-escopo", "escolher", "aprovar-solucao"])
        publica = {k: v for p in d["passos"] for k, v in p.get("publica", {}).items()}
        self.assertEqual(publica, {"escopo": "escopo.md", "solucao": "solucao.md"})

    def test_incidente(self):
        d = self.carregar("incidente")
        self.assertEqual((d["limite_usd"], d["codigo"]), (4, "opcional"))
        self.assertEqual([p["id"] for p in d["passos"]],
                         ["registros", "codigo", "diagnostico", "critica", "confirmar-causa", "relatorio", "revisao", "aprovar"])

    def test_entrega(self):
        d = self.carregar("entrega")
        self.assertEqual((d["limite_usd"], d["codigo"]), (4, "obrigatorio"))
        self.assertEqual(d["passos"][-1]["publica"], {"handoff": "handoff.md"})


if __name__ == "__main__":
    unittest.main()
