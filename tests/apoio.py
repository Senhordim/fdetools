import json, os, shutil, subprocess, sys, tempfile, unittest
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent


class ComWorkspace(unittest.TestCase):
    """Cada teste roda numa cópia descartável do workspace, sem clientes reais."""

    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)
        self.raiz = Path(self._tmp.name).resolve() / "ws"
        self.raiz.mkdir()
        for pasta in ("tools", "modelos"):
            shutil.copytree(REPO / pasta, self.raiz / pasta)
        self.env = {k: v for k, v in os.environ.items() if k != "FDE_CLIENTE"}

    def fde(self, *args, ok=True):
        r = subprocess.run([sys.executable, str(self.raiz / "tools/fde.py"), *args],
                           capture_output=True, text=True, env=self.env)
        if ok:
            self.assertEqual(r.returncode, 0, r.stderr)
        else:
            self.assertEqual(r.returncode, 1, r.stdout + r.stderr)
        return r.stdout + r.stderr

    def guarda(self, ferramenta, cwd=None, **entrada):
        evento = json.dumps({"tool_name": ferramenta, "tool_input": entrada,
                             "cwd": str(cwd or self.raiz)})
        r = subprocess.run([sys.executable, str(self.raiz / "tools/guarda.py")], input=evento,
                           capture_output=True, text=True, env=self.env)
        self.assertEqual(r.returncode, 0, r.stderr)
        if not r.stdout.strip():
            return None
        return json.loads(r.stdout)["hookSpecificOutput"]["permissionDecision"]
