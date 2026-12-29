import json, os, shutil, signal, subprocess, sys, time, unittest
from apoio import ComWorkspace

INV, REV = "fde-investigador", "fde-revisor"
PASSOS = [
    {"id": "plano", "agente": INV, "produz": "tarefas"},
    {"id": "ok", "checkpoint": "Aprovar o plano?", "depende": ["plano"]},
    {"id": "construir", "agente": INV, "depende": ["ok"], "para_cada": "plano", "revisor": REV},
    {"id": "final", "agente": REV, "depende": ["construir"], "revisa": "construir"},
    {"id": "receber", "checkpoint": "Receber?", "depende": ["final"], "publica": {"construir": "construcao.md"}},
]
TESTAR = "python3 -m unittest discover -s testes -t ."
FALHO = "import unittest\nclass T(unittest.TestCase):\n    def test_x(self): self.fail('QUEBROU')\n"


def tarefa(n):
    return {"titulo": f"Tarefa {n}", "descricao": f"DESC{n}", "pronto_quando": f"PRONTO{n}", "arquivos": [f"m{n}.py"]}


def teste(modulo):
    return f"import unittest, {modulo}\nclass T(unittest.TestCase):\n    def test_x(self): self.assertEqual({modulo}.V, 1)\n"


def faz(n, **k):
    return {"arquivos": {f"m{n}.py": "V = 1\n", f"testes/test_m{n}.py": teste(f"m{n}")}, **k}


REPROVA = {"dados": {"veredito": "reprovado", "motivos": ["MOTIVO"]}}


class TestConstrucao(ComWorkspace):
    def setUp(self):
        super().setUp()
        self.casa = self.raiz.parent / (self.raiz.name + "-casa"); self.addCleanup(shutil.rmtree, self.casa, True)
        plugin = self.casa / "sp"; plugin.mkdir(parents=True)
        (self.casa / ".claude/plugins").mkdir(parents=True)
        (self.casa / ".claude/plugins/installed_plugins.json").write_text(json.dumps(
            {"version": 2, "plugins": {"superpowers@x": [{"installPath": str(plugin)}]}}))
        self.env.update(HOME=str(self.casa), **{f"GIT_{q}_{c}": v for q in ("AUTHOR", "COMMITTER")
                                                for c, v in (("NAME", "Pessoa"), ("EMAIL", "p@x"))})
        self.git("init", "-q", "-b", "main")
        (self.raiz / "m0.py").write_text("V = 1\n"); (self.raiz / "testes").mkdir()
        (self.raiz / "testes/__init__.py").write_text(""); (self.raiz / "testes/test_m0.py").write_text(teste("m0"))
        (self.base / ".gitignore").write_text("*\n")
        self.git("add", "m0.py", "testes"); self.git("commit", "-qm", "inicio")
        self.git("checkout", "-qb", "da-pessoa")
        (self.raiz / "m0.py").write_text("V = 1  # em andamento\n"); (self.raiz / "novo da pessoa ç.txt").write_text("x")
        self.claude_falso(); self.squad("t", PASSOS, codigo="obrigatorio")
        self.pessoa = self.retrato()

    def git(self, *args):
        return subprocess.run(["git", *args], cwd=self.raiz, env=self.env, check=True, capture_output=True, text=True).stdout.strip()

    def retrato(self):
        return (self.git("status", "--porcelain", "--", ".", ":!.claude"), self.git("rev-parse", "HEAD", "main"),
                self.git("symbolic-ref", "HEAD"), (self.raiz / "m0.py").read_text())

    def s(self, *args, **k):
        return self.fde("squad", *args, **k)

    def comecar(self, roteiro=None, tarefas=2, preparar="", testar=TESTAR, tem_testes=True, aprovar=True, limite="50"):
        plano = {"tarefas": [tarefa(n) for n in range(1, tarefas + 1)], "tem_testes": tem_testes,
                 "comandos": {"preparar": preparar, "testar": testar}}
        padrao = {f"construir-t{n}": [faz(n)] for n in range(1, 5)}
        self.roteiro({"plano": [{"dados": plano}], **padrao, **(roteiro or {})})
        self.s("rodar", "t", "PEDIDO", "--limite", limite)
        if aprovar:
            self.s("aprovar")
            return self.s("continuar")

    @property
    def exec(self):
        return next((self.base / "execucoes").iterdir())

    @property
    def arvore(self):
        return self.base / "arvores" / self.exec.name

    @property
    def branch(self):
        return "fde/" + self.exec.name

    def progresso(self):
        return json.loads((self.exec / "construir/progresso.json").read_text())

    def titulos(self):
        return self.git("log", "--format=%s", "--reverse", f"main..{self.branch}").split("\n")

    def quantas(self, passo):
        return len(self.chamadas(passo))

    def test_caminho_feliz(self):
        saida = self.comecar()
        self.assertIn("Receber?", saida)
        self.assertEqual(self.titulos(), ["Tarefa 1", "Tarefa 2"])
        self.assertEqual(self.git("log", "-1", "--format=%an <%ae>", self.branch), "Pessoa <p@x>")
        self.assertEqual(self.git("show", f"{self.branch}:m2.py"), "V = 1")
        self.assertEqual(self.retrato(), self.pessoa)
        relatorio = (self.exec / "construir/v1.md").read_text()
        for trecho in (self.branch, "Tarefa 1", "Tarefa 2", TESTAR, "Nada foi enviado"):
            self.assertIn(trecho, relatorio)
        self.assertIn("m1.py", self.chamadas("construir-t1-revisao")[0]["pedido"] and
                      (self.exec / "construir/t1-1.diff").read_text())
        saida = self.s("aprovar")
        self.assertIn("Concluída", saida); self.assertIn(self.branch, saida)
        self.assertFalse(self.arvore.exists())
        self.assertEqual(self.git("worktree", "list").count("\n"), 0)
        self.assertEqual(self.titulos(), ["Tarefa 1", "Tarefa 2"])
        self.assertEqual(self.retrato(), self.pessoa)

    def test_programador_isolado_e_bem_informado(self):
        self.comecar()
        c = self.chamadas("construir-t2")[0]
        self.assertEqual(c["cwd"], os.path.realpath(self.arvore))
        for trecho in ("DESC2", "PRONTO2", "PEDIDO", "INSTRUCAO construir", TESTAR, "m2.py"):
            self.assertIn(trecho, c["pedido"])
        a = c["args"]; valor = lambda n: a[a.index(n) + 1]
        cfg = json.loads(valor("--settings"))["sandbox"]
        self.assertTrue(cfg["enabled"] and cfg["failIfUnavailable"]); self.assertFalse(cfg["allowUnsandboxedCommands"])
        self.assertEqual(cfg["network"]["allowedDomains"], [])
        self.assertIn(os.path.realpath(self.raiz / ".git"), cfg["filesystem"]["denyWrite"])
        self.assertEqual(valor("--setting-sources"), "local")
        self.assertEqual(valor("--plugin-dir"), str(self.casa / "sp"))
        self.assertIn("--strict-mcp-config", a)
        r = self.chamadas("construir-t2-revisao")[0]
        self.assertEqual(r["args"][r["args"].index("--agent") + 1], REV)
        self.assertIn("PRONTO2", r["pedido"]); self.assertIn("t2-1.diff", r["pedido"])

    def test_teste_quebrado_volta_e_nao_vira_commit(self):
        ruim = {"arquivos": {"m1.py": "V = 2\n", "testes/test_m1.py": teste("m1")}}
        self.comecar({"construir-t1": [ruim, faz(1)]}, tarefas=1)
        self.assertEqual(self.titulos(), ["Tarefa 1"])
        self.assertIn("2 != 1", self.chamadas("construir-t1")[1]["pedido"])
        self.assertEqual(self.quantas("construir-t1-revisao"), 1)

    def test_revisor_reprova_e_motivo_volta(self):
        self.comecar({"construir-t1-revisao": [REPROVA, {}]}, tarefas=1)
        self.assertIn("MOTIVO", self.chamadas("construir-t1")[1]["pedido"])
        self.assertEqual(self.titulos(), ["Tarefa 1"])

    def test_terceira_falha_pausa_e_continuar_recomeca(self):
        ruim = {"arquivos": {"testes/test_m1.py": FALHO}}
        saida = self.comecar({"construir-t1": [ruim, ruim, ruim, faz(1)]})
        self.assertIn("Tarefa 1", saida); self.assertIn("QUEBROU", saida)
        self.assertEqual(self.quantas("construir-t1"), 3)
        self.assertEqual(self.git("rev-parse", self.branch), self.git("rev-parse", "main"))
        self.assertIn("Receber?", self.s("continuar"))
        self.assertIn("QUEBROU", self.chamadas("construir-t1")[3]["pedido"])

    def test_kill_nao_refaz_tarefa_pronta_nem_perde_custo(self):
        self.comecar({"construir-t2": [{"dormir": 30}, faz(2)]}, aprovar=False)
        self.s("aprovar")
        p = subprocess.Popen([sys.executable, str(self.base / "motor/fde.py"), "squad", "continuar"], env=self.env,
                             cwd=self.raiz, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        limite = time.time() + 20
        while not list((self.falso / "chamadas").glob("construir-t2-1.json")):
            self.assertLess(time.time(), limite); time.sleep(0.05)
        p.kill(); p.wait(); os.killpg(self.chamadas("construir-t2")[0]["pid"], signal.SIGKILL)
        self.assertIn("0.03", self.s("status"))  # plano, tarefa 1 e a revisão dela
        self.assertIn("Receber?", self.s("continuar"))
        self.assertEqual((self.quantas("construir-t1"), self.quantas("construir-t2")), (1, 2))
        self.assertEqual(self.titulos(), ["Tarefa 1", "Tarefa 2"])

    def test_testes_que_ja_falhavam_pausam_antes(self):
        self.git("stash", "-q"); (self.raiz / "testes/test_m0.py").write_text(FALHO)
        self.git("commit", "-qam", "quebrado")
        saida = self.comecar()
        self.assertIn("já falham", saida); self.assertIn("QUEBROU", saida)
        self.assertEqual(self.quantas("construir-t1"), 0)

    def test_projeto_sem_testes_nao_confere_antes(self):
        self.assertIn("Receber?", self.comecar(tem_testes=False, tarefas=1))

    def test_limite_de_custo_entre_tarefas(self):
        saida = self.comecar({"construir-t1": [faz(1, custo=3)]}, limite="2")
        self.assertIn("--limite", saida)
        self.assertEqual((self.titulos(), self.quantas("construir-t2")), (["Tarefa 1"], 0))
        self.assertIn("Receber?", self.s("continuar", "--limite", "9"))

    def test_commit_e_troca_de_branch_do_agente_sao_desfeitos(self):
        mexe = ["git add -A; git commit -qm DO-AGENTE; git checkout -qb desvio; echo 'V = 1' > extra.py"]
        self.comecar({"construir-t1": [faz(1, comandos=mexe)]}, tarefas=1)
        self.assertEqual(self.titulos(), ["Tarefa 1"])
        self.assertIn("extra.py", self.git("show", "--name-only", "--format=", self.branch))
        self.assertIn("extra.py", (self.exec / "construir/v1.md").read_text())  # não estava no plano
        self.assertEqual(self.retrato(), self.pessoa)

    def test_sobras_ficam_fora_do_commit(self):
        testar = TESTAR + " && echo x > cobertura.out"
        self.comecar({"construir-t1": [faz(1, comandos=["mkdir -p __pycache__ && echo x > __pycache__/a.pyc"])]},
                     preparar="mkdir -p dep && echo x > dep/ç.txt", testar=testar)
        nomes = self.git("-c", "core.quotePath=false", "diff", "--name-only", f"main..{self.branch}")
        self.assertEqual(nomes.split(), ["m1.py", "m2.py", "testes/test_m1.py", "testes/test_m2.py"])
        self.assertTrue((self.arvore / "dep/ç.txt").exists())

    def test_preparar_falho_pausa(self):
        saida = self.comecar(preparar="echo SEM-PACOTE; exit 1")
        self.assertIn("SEM-PACOTE", saida); self.assertEqual(self.quantas("construir-t1"), 0)

    def test_reprovacao_final_e_rejeicao_viram_tarefa(self):
        self.comecar({"final": [REPROVA, {}]}, tarefas=1)
        self.assertIn("MOTIVO", self.chamadas("construir-t2")[0]["pedido"])
        self.assertEqual(len(self.titulos()), 2)
        self.s("rejeitar", "--motivo", "QUERO-MAIS")
        self.assertIn("Receber?", self.s("continuar"))
        self.assertIn("QUERO-MAIS", self.chamadas("construir-t3")[0]["pedido"])
        self.assertEqual((len(self.titulos()), self.quantas("construir-t1")), (3, 1))

    def test_agente_que_falha_duas_vezes_pausa(self):
        saida = self.comecar({"construir-t1": [{"is_error": True, "result": "Please run /login"}]})
        self.assertIn("/login", saida); self.assertEqual(self.quantas("construir-t1"), 2)

    def test_cancelar_preserva_a_branch(self):
        self.comecar()
        self.assertIn(self.branch, self.s("cancelar"))
        self.assertFalse(self.arvore.exists()); self.assertEqual(len(self.titulos()), 2)
        self.assertEqual(self.retrato(), self.pessoa)


if __name__ == "__main__":
    unittest.main()
