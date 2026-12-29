import shutil, signal, subprocess, sys, time, unittest
from apoio_construcao import REPROVA, TESTAR, ComConstrucao, faz

SUJA = f"echo x > cobertura.out; mkdir -p relatorios; echo x > relatorios/j.xml; {TESTAR}"


class TestFalhas(ComConstrucao):
    def motor(self, *args):
        return subprocess.Popen([sys.executable, str(self.base / "motor/fde.py"), "squad", *args], env=self.env,
                                cwd=self.raiz, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)

    def esperar(self, condicao):
        limite = time.time() + 20
        while not condicao():
            self.assertLess(time.time(), limite); time.sleep(0.05)

    def test_sobras_dos_testes_nao_entram_apos_segunda_rodada(self):
        ruim = {"arquivos": {"m1.py": "V = 2\n", **{k: v for k, v in faz(1)["arquivos"].items() if k != "m1.py"}}}
        self.comecar({"construir-t1": [ruim, faz(1), faz(1)], "construir-t1-revisao": [REPROVA, {}]}, tarefas=1, testar=SUJA)
        self.assertEqual(self.git("diff", "--name-only", "main", self.branch).split("\n"), ["m1.py", "testes/test_m1.py"])

    def _parar_nos_testes(self, sinal):
        """Interrompe o motor com o teste da tarefa 1 travado."""
        testar = f"{TESTAR} && if [ -f m1.py ] && [ -f '{self.casa}/travar' ]; then echo x > sobra.txt; echo $$; sleep 30; fi"
        (self.casa / "travar").write_text("")
        self.comecar(tarefas=1, testar=testar, aprovar=False); self.s("aprovar")
        p = self.motor("continuar")
        self.esperar(lambda: (self.arvore / "sobra.txt").exists())
        p.send_signal(sinal); p.wait(timeout=15)
        (self.casa / "travar").unlink()

    def test_interromper_durante_os_testes_nao_conta_como_falha(self):
        self._parar_nos_testes(signal.SIGTERM)
        t = self.progresso()["tarefas"][0]
        self.assertEqual((t["voltas"], t["critica"]), (0, None))
        self.assertIn("Receber?", self.s("continuar"))
        self.assertNotIn("Tarefa devolvida", self.chamadas("construir-t1")[-1]["pedido"])
        self.assertNotIn("sobra.txt", self.git("diff", "--name-only", "main", self.branch))

    def test_kill_durante_os_testes_encerra_o_teste_orfao(self):
        self._parar_nos_testes(signal.SIGKILL)
        self.importar_motor()
        marca = self.isolamento.marca(self.arvore)
        vivos = lambda: [pid for pid, comando in self.construcao._processos() if marca in comando]
        if sys.platform == "darwin":  # no Linux o bwrap já morre com o motor
            self.assertTrue(vivos())
        self.assertIn("Receber?", self.s("continuar"))
        self.esperar(lambda: not vivos())
        self.assertNotIn("sobra.txt", self.git("diff", "--name-only", "main", self.branch))

    def test_cancelar_de_novo_limpa_copia_que_sobrou(self):
        self.comecar(tarefas=1); self.s("aprovar")
        self.git("worktree", "add", "-q", str(self.arvore), self.branch)  # como uma queda no meio da limpeza deixaria
        self.assertIn(self.branch, self.s("cancelar", self.exec.name))
        self.assertFalse(self.arvore.exists()); self.git("checkout", "-q", "--ignore-other-worktrees", "da-pessoa")
        self.assertEqual(self.git("worktree", "list").count("\n"), 0)
        self.assertIn("já está concluida", self.s("cancelar", self.exec.name, ok=False))

    def test_worktree_da_pessoa_fora_do_lugar_continua_registrado(self):
        dela = self.casa / "dela"; self.git("worktree", "add", "-q", "-b", "outra", str(dela))
        shutil.move(dela, self.casa / "guardado")
        self.comecar(tarefas=1); self.s("aprovar")
        shutil.move(self.casa / "guardado", dela)
        subprocess.run(["git", "status"], cwd=dela, check=True, capture_output=True)

    def test_programador_nao_recebe_credenciais(self):
        self.env.update(FICTICIO_TOKEN="x", FICTICIO_URL="postgres://eu:senha@db/x", FICTICIO_COMUM="ok", CLAUDE_FICTICIO_TOKEN="login")
        self.comecar(tarefas=1)
        c = self.chamadas("construir-t1")[0]; env = c["env"]
        # Com as credenciais escondidas dos comandos, o Claude Code ignora o acceptEdits: editar exige regra.
        self.assertIn("Edit(./**)", c["args"][c["args"].index("--allowedTools") + 1])
        self.assertEqual({k for k in env if "FICTICI" in k}, {"FICTICIO_COMUM", "CLAUDE_FICTICIO_TOKEN"})

    def test_diff_do_revisor_ignora_ferramenta_da_pessoa(self):
        self.git("config", "diff.external", "echo EXTERNO")
        self.comecar(tarefas=1)
        for nome in ("t1-1.diff", "completo.diff"):
            texto = (self.exec / "construir" / nome).read_text()
            self.assertIn("+V = 1", texto); self.assertNotIn("EXTERNO", texto)

    def test_projeto_em_subpasta_de_repositorio(self):
        shutil.rmtree(self.raiz / ".git")
        topo = self.raiz.parent
        self.importar_motor()
        self.construcao.git = lambda *a, **k: str(topo) if "--show-toplevel" in a else "x"
        aviso = self.construcao.impedimento()
        self.assertIn(str(topo), aviso); self.assertNotIn("git init", aviso)


if __name__ == "__main__":
    unittest.main()
