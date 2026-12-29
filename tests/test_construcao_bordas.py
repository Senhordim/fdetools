import json, os, shutil, unittest
from apoio_construcao import FALHO, ComConstrucao, faz

CAIU = {"is_error": True, "result": "caiu"}


class TestBordas(ComConstrucao):
    def relatorio(self):
        return (self.exec / "construir/v1.md").read_text()

    def _morrer_entre_commit_e_registro(self):
        self.comecar(tarefas=1, aprovar=False); self.s("aprovar"); self.importar_motor()
        gravar = self.execucao.Execucao.gravar_progresso

        def cair(e, passo, dados):
            if self.git("log", "--format=%s", "-1", self.branch) == "Tarefa 1":
                raise RuntimeError("queda")
            gravar(e, passo, dados)
        self.execucao.Execucao.gravar_progresso = cair
        with self.assertRaisesRegex(RuntimeError, "queda"):
            self.motor.executar(self.execucao.Execucao.pendentes()[0], lambda _: None)

    def test_queda_entre_commit_e_registro_nao_refaz_a_tarefa(self):
        self._morrer_entre_commit_e_registro()
        self.assertIn("Receber?", self.s("continuar"))
        self.assertEqual((self.titulos(), self.quantas("construir-t1")), (["Tarefa 1"], 1))
        self.assertIn("`testes/test_m1.py`", self.relatorio())

    def test_cancelar_depois_dessa_queda_preserva_o_commit(self):
        self._morrer_entre_commit_e_registro()
        self.assertIn(self.branch, self.s("cancelar")); self.assertEqual(self.titulos(), ["Tarefa 1"])

    def test_branch_e_tag_criadas_pelo_agente_aparecem_no_relatorio(self):
        self.comecar({"construir-t1": [faz(1, comandos=["git branch desvio; git tag marco"])]}, tarefas=1)
        self.assertIn("`desvio`", self.relatorio()); self.assertIn("`marco`", self.relatorio())
        self.assertNotIn("`da-pessoa`", self.relatorio())

    def test_copia_apagada_prepara_sem_codigo_de_agente(self):
        self.comecar({"construir-t2": [CAIU, CAIU, faz(2)]}, preparar="mkdir -p dep && ls > dep/visto.txt")
        shutil.rmtree(self.arvore)
        self.assertIn("Receber?", self.s("continuar"))
        visto = (self.arvore / "dep/visto.txt").read_text()
        self.assertIn("m0.py", visto); self.assertNotIn("m1.py", visto)
        self.assertEqual(self.titulos(), ["Tarefa 1", "Tarefa 2"])
        self.assertEqual(self.git("ls-tree", "-r", "--name-only", self.branch).split("\n"),
                         ["m0.py", "m1.py", "m2.py", *(f"testes/{n}.py" for n in ("__init__", "test_m0", "test_m1", "test_m2"))])

    def test_testes_que_ja_falhavam_explicam_o_isolamento(self):
        self.git("stash", "-q"); (self.raiz / "testes/test_m0.py").write_text(FALHO)
        self.git("commit", "-qam", "quebrado")
        saida = self.comecar()
        self.assertIn("sem rede", saida); self.assertIn(".env", saida)

    def test_protege_o_git_real_quando_ele_fica_em_outro_lugar(self):
        real = self.casa / "git-real"
        self.git("init", "-q", "--separate-git-dir", str(real))
        self.comecar(tarefas=1)
        a = self.chamadas("construir-t1")[0]["args"]
        negados = json.loads(a[a.index("--settings") + 1])["sandbox"]["filesystem"]["denyWrite"]
        self.assertIn(os.path.realpath(real), negados)

    def test_repositorio_criado_pelo_agente_vira_arquivos_comuns(self):
        r = faz(1, comandos=["git init -q vazio", "git init -q cheio && cd cheio && git add . && git commit -qm x"])
        r["arquivos"].update({"vazio/a.txt": "a", "cheio/b.txt": "b"})
        self.comecar({"construir-t1": [r]}, tarefas=1, preparar="git init -q dep")
        nomes = self.git("diff", "--name-only", "main", self.branch).split("\n")
        self.assertEqual(nomes, ["cheio/b.txt", "m1.py", "testes/test_m1.py", "vazio/a.txt"])
        self.assertIn("cheio", self.relatorio())
        self.assertTrue((self.arvore / "dep/.git").exists())

    def test_relatorio_fala_dos_commits_e_nao_cita_pasta_que_some(self):
        saida = self.comecar(tarefas=1)
        self.assertIn("sem assinatura", self.relatorio()); self.assertIn("hooks", self.relatorio())
        self.assertNotIn(str(self.arvore), self.relatorio())
        self.assertIn(str(self.arvore), saida)
        self.assertIn(str(self.arvore), self.chamadas("final")[0]["pedido"])

    def test_quem_planeja_sabe_o_que_nao_esta_no_commit(self):
        self.git("stash", "-q"); (self.raiz / ".env.local").write_text("A=1\n")
        self.git("add", "-f", ".env.local"); self.git("commit", "-qm", "env"); self.git("stash", "pop", "-q")
        (self.raiz / ".env.local").write_text("SENHA=ficticia\n")
        self.comecar(tarefas=1)
        arquivo = self.exec / "nao-commitadas.md"
        self.assertIn(str(arquivo), self.chamadas("plano")[0]["pedido"])
        self.assertNotIn(str(arquivo), self.chamadas("final")[0]["pedido"])
        texto = arquivo.read_text()
        self.assertIn("em andamento", texto); self.assertIn("novo da pessoa ç.txt", texto)
        self.assertNotIn("ficticia", texto)


if __name__ == "__main__":
    unittest.main()
