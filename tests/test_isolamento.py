import os, time, unittest
from pathlib import Path
from apoio import ComWorkspace


class TestIsolamento(ComWorkspace):
    def setUp(self):
        super().setUp()
        self.env["MEU_TOKEN"] = "segredo-ficticio"
        self.importar_motor()
        if self.isolamento.disponivel():
            self.skipTest(self.isolamento.disponivel())
        self.arvore = self.base / "arvores/e 1 ç"; self.arvore.mkdir(parents=True)
        self.tmp = self.base / "arvores/e 1 ç-tmp"; self.tmp.mkdir()
        (self.raiz / ".env").write_text("SENHA=ficticia")
        (self.raiz / "app").mkdir(); (self.raiz / "app/.env.local").write_text("SENHA=ficticia")
        (self.raiz / ".git/hooks").mkdir(parents=True)

    def rodar(self, comando, **k):
        k.setdefault("timeout", 20)
        return self.isolamento.rodar(comando, self.arvore, self.tmp, **k)

    def test_escreve_dentro_e_na_temporaria(self):
        codigo, saida = self.rodar('echo oi > "a ç.txt" && cat "a ç.txt" && echo x > "$TMPDIR/b" && pwd')
        self.assertEqual(codigo, 0, saida)
        self.assertIn("oi", saida); self.assertTrue((self.tmp / "b").exists())

    def test_nao_escreve_fora(self):
        for alvo in (self.raiz / "x", self.raiz / ".git/hooks/pre-commit", self.registros / "projeto.md",
                     Path.home() / "fdetools-nao-deveria-existir"):
            codigo, _ = self.rodar(f"echo x >> '{alvo}'")
            self.assertNotEqual(codigo, 0, alvo)
        self.assertFalse((Path.home() / "fdetools-nao-deveria-existir").exists())
        self.assertFalse((self.raiz / "x").exists())

    def test_sem_rede_mas_com_localhost(self):
        externo = "import socket; socket.create_connection(('1.1.1.1', 53), 3)"
        self.assertNotEqual(self.rodar(f'python3 -c "{externo}"')[0], 0)
        for endereco in ("127.0.0.1", "0.0.0.0"):
            interno = (f"import socket; s=socket.socket(); s.bind(('{endereco}',0)); s.listen(); "
                       "socket.create_connection(('127.0.0.1', s.getsockname()[1]), 3)")
            codigo, saida = self.rodar(f'python3 -c "{interno}"')
            self.assertEqual(codigo, 0, saida)

    def test_nao_le_segredos(self):
        self.assertEqual({p.name for p in self.isolamento.segredos() if self.raiz in p.parents}, {".env", ".env.local"})
        for alvo in (".env", "app/.env.local"):
            codigo, saida = self.rodar(f"cat '{self.raiz / alvo}'")
            self.assertNotIn("ficticia", saida); self.assertNotEqual(codigo, 0)
        self.assertNotIn("segredo-ficticio", self.rodar("env")[1])

    def test_tempo_esgotado_encerra_os_filhos(self):
        inicio = time.time()
        codigo, _ = self.rodar("sleep 30 & echo $! > filho; wait", timeout=1.5)
        self.assertEqual(codigo, 124); self.assertLess(time.time() - inicio, 10)
        if os.uname().sysname == "Darwin":  # no Linux o número é o de dentro do isolamento
            filho = int((self.arvore / "filho").read_text())
            with self.assertRaises(ProcessLookupError):
                for _ in range(100):  # o sistema leva um instante para recolher o órfão
                    os.kill(filho, 0); time.sleep(0.05)

    def test_saida_longa_fica_com_o_final(self):
        codigo, saida = self.rodar("python3 -c \"print('a'*50000); print('FIM')\"; exit 3")
        self.assertEqual(codigo, 3); self.assertLessEqual(len(saida), 8000); self.assertIn("FIM", saida)


if __name__ == "__main__":
    unittest.main()
