import importlib, json, os, shutil, subprocess, sys, tempfile, unittest
from pathlib import Path
from unittest import mock

REPO = Path(__file__).resolve().parent.parent
PACOTE = REPO / "pacote"


class ComWorkspace(unittest.TestCase):
    """Cada teste roda num projeto temporário com o fdetools instalado."""
    IDIOMA = "pt-BR"

    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory(prefix="proj eto ç ")
        self.addCleanup(self._tmp.cleanup)
        self.raiz = Path(self._tmp.name).resolve()
        self.base = self.raiz / ".fdetools"
        sem_cache = shutil.ignore_patterns("__pycache__")
        shutil.copytree(PACOTE / "fdetools", self.base, ignore=sem_cache)
        textos = PACOTE / "idiomas" / self.IDIOMA
        shutil.copytree(textos / "fdetools", self.base, dirs_exist_ok=True)
        shutil.copytree(textos / "claude", self.raiz / ".claude")
        (self.base / "manifesto.json").write_text(json.dumps({"idioma": self.IDIOMA}))
        shutil.copytree(self.base / "modelos/registros", self.base / "registros")
        self.registros = self.base / "registros"
        self.env = {k: v for k, v in os.environ.items() if not k.startswith("FDE_")}

    def claude_falso(self, roteiro=None):
        """Põe o dublê no PATH e devolve a pasta em que ele registra as chamadas."""
        falso = self.raiz.parent / (self.raiz.name + "-falso")
        self.addCleanup(shutil.rmtree, falso, True)
        (falso / "bin").mkdir(parents=True)
        executavel = falso / "bin/claude"
        executavel.write_text(f'#!/bin/sh\nexec "{sys.executable}" "{REPO / "tests/claude_falso.py"}" "$@"\n')
        executavel.chmod(0o755)
        self.falso = falso
        self.roteiro(roteiro or {})
        self.env.update(PATH=f"{falso / 'bin'}:{self.env['PATH']}", FDE_FALSO=str(falso))

    def importar_motor(self):
        """Importa os módulos da cópia instalada, para que os caminhos sejam os do projeto de teste."""
        nomes = ("nucleo", "sensiveis", "definicao", "execucao", "agente", "isolamento", "construcao", "motor")
        for m in nomes:
            sys.modules.pop(m, None)
        caminho = str(self.base / "motor")
        sys.path.insert(0, caminho); self.addCleanup(sys.path.remove, caminho)
        for m in nomes:
            if (self.base / "motor" / f"{m}.py").exists():
                setattr(self, m, importlib.import_module(m))
        p = mock.patch.dict(os.environ, self.env); p.start(); self.addCleanup(p.stop)

    def criar_execucao(self, slug="t", entrada="pedido", limite=5, anexos=()):
        d = self.definicao.carregar(self.base / "squads" / slug, self.raiz / ".claude/agents")
        return self.execucao.Execucao.criar(slug, d, entrada, limite, self.execucao.ler_anexos(anexos))

    def roteiro(self, r):
        (self.falso / "roteiro.json").write_text(json.dumps(r))

    def chamadas(self, passo=None):
        achadas = {p.stem: json.loads(p.read_text()) for p in (self.falso / "chamadas").glob("*.json")}
        return achadas if passo is None else [achadas[k] for k in sorted(achadas) if k.rsplit("-", 1)[0] == passo]

    def squad(self, slug, passos, **campos):
        """Instala uma squad de teste; as instruções são geradas a partir dos ids."""
        pasta = self.base / "squads" / slug
        (pasta / "passos").mkdir(parents=True)
        for p in passos:
            if "agente" in p:
                (pasta / "passos" / f"{p['id']}.md").write_text(f"INSTRUCAO {p['id']}")
        (pasta / "squad.json").write_text(json.dumps(
            {"nome": slug, "descricao": "d", "entrada": "?", "limite_usd": 5, "passos": passos, **campos}))

    def fde(self, *args, ok=True, entrada=None):
        r = subprocess.run([sys.executable, str(self.base / "motor/fde.py"), *args],
                           capture_output=True, text=True, env=self.env, cwd=self.raiz, input=entrada)
        self.assertEqual(r.returncode, 0 if ok else 1, r.stdout + r.stderr)
        self.assertNotIn("Traceback", r.stderr)
        return r.stdout + r.stderr

    def guarda(self, ferramenta, cwd=None, **entrada):
        evento = json.dumps({"tool_name": ferramenta, "tool_input": entrada,
                             "cwd": str(cwd or self.raiz)})
        r = subprocess.run([sys.executable, str(self.base / "motor/guarda.py")], input=evento,
                           capture_output=True, text=True, env=self.env)
        self.assertEqual(r.returncode, 0, r.stderr)
        if not r.stdout.strip():
            return None
        return json.loads(r.stdout)["hookSpecificOutput"]["permissionDecision"]
