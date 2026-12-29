import shutil, unittest
from apoio_construcao import FALHO, ComConstrucao, faz, teste


class TestComandos(ComConstrucao):
    def recusa(self, *trechos):
        saida = self.s("rodar", "t", "p", ok=False)
        for t in trechos:
            self.assertIn(t, saida)
        self.assertEqual(list(self.base.glob("execucoes/*")), [])

    def test_rodar_recusa_sem_superpowers(self):
        shutil.rmtree(self.casa / ".claude"); self.recusa("superpowers", "claude plugin install")

    def test_rodar_recusa_sem_commit_ou_sem_git(self):
        shutil.rmtree(self.raiz / ".git"); self.recusa("git init")
        self.git("init", "-q"); self.recusa("commit")

    def test_rodar_avisa_sobre_mudancas_nao_commitadas(self):
        self.roteiro({}); self.assertIn("não commitadas", self.s("rodar", "t", "p"))

    def test_orientacao_chega_ao_programador_uma_vez(self):
        ruim = {"arquivos": {"testes/test_m1.py": FALHO}}
        self.comecar({"construir-t1": [ruim, ruim, ruim, ruim, ruim, ruim, faz(1)]}, tarefas=1)
        self.s("continuar", "--orientacao", "USE-V-IGUAL-A-1"); self.s("continuar")
        pedidos = [c["pedido"] for c in self.chamadas("construir-t1")]
        self.assertEqual(["USE-V-IGUAL-A-1" in p for p in pedidos], [False] * 3 + [True] * 3 + [False])

    def test_orientacao_transforma_testes_falhos_na_primeira_tarefa(self):
        self.git("stash", "-q"); (self.raiz / "testes/test_m0.py").write_text(FALHO)
        self.git("commit", "-qam", "quebrado")
        conserta = {"arquivos": {"testes/test_m0.py": teste("m0")}}
        self.comecar({"construir-t1": [conserta], "construir-t2": [faz(1)]}, tarefas=1)
        self.assertIn("Receber?", self.s("continuar", "--orientacao", "pode consertar"))
        self.assertEqual(self.git("log", "--format=%s", "--reverse", f"HEAD..{self.branch}").split("\n"),
                         ["Fazer os testes existentes passarem", "Tarefa 1"])

    def test_orientacao_sem_construcao_e_recusada(self):
        self.comecar(aprovar=False)
        self.assertIn("orientação", self.s("continuar", "--orientacao", "x", ok=False))

    def test_status_mostra_as_tarefas(self):
        self.comecar({"construir-t2": [{"is_error": True, "result": "caiu"}]})
        s = self.s("status")
        self.assertIn("✓ 1. Tarefa 1", s); self.assertIn("2. Tarefa 2", s); self.assertNotIn("✓ 2.", s)

    def test_cancelar_preserva_a_branch(self):
        self.comecar()
        self.assertIn(self.branch, self.s("cancelar"))
        self.assertFalse(self.arvore.exists()); self.assertEqual(len(self.titulos()), 2)
        self.assertEqual(self.retrato(), self.pessoa)


if __name__ == "__main__":
    unittest.main()
