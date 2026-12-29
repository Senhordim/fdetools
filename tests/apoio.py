import json, os, shutil, subprocess, sys, tempfile, unittest
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
PACOTE = REPO / "pacote"


class ComWorkspace(unittest.TestCase):
    """Cada teste roda num projeto temporário com o fdetools instalado."""

    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory(prefix="proj eto ç ")
        self.addCleanup(self._tmp.cleanup)
        self.raiz = Path(self._tmp.name).resolve()
        self.base = self.raiz / ".fdetools"
        sem_cache = shutil.ignore_patterns("__pycache__")
        shutil.copytree(PACOTE / "fdetools", self.base, ignore=sem_cache)
        shutil.copytree(PACOTE / "claude", self.raiz / ".claude", ignore=sem_cache)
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

    def fde(self, *args, ok=True):
        r = subprocess.run([sys.executable, str(self.base / "motor/fde.py"), *args],
                           capture_output=True, text=True, env=self.env, cwd=self.raiz)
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
