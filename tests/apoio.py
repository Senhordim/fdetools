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
