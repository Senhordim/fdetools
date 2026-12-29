"""Projeto git de mentira e plano pronto para testar a construção."""
import json, shutil, subprocess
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


class ComConstrucao(ComWorkspace):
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
