import os, resource, sys, time, unittest
from pathlib import Path
from apoio import ComWorkspace


class TestIsolamento(ComWorkspace):
    def setUp(self):
        super().setUp()
        for nome in ("MEU_TOKEN", "STRIPE_KEY", "GH_PAT", "NPM_AUTH"):
            self.env[nome] = "segredo-ficticio"
        self.env["ENDERECO_DO_BANCO"] = "postgres://eu:segredo-ficticio@db/x"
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

    def test_filho_que_segura_a_saida_nao_prende_o_motor(self):
        inicio = time.time()
        self.assertEqual(self.rodar("sleep 25 & echo PASSOU")[0], 0)
        solto = "import subprocess; subprocess.Popen(['sleep', '12'], start_new_session=True); print('PASSOU')"
        self.assertEqual(self.rodar(f'python3 -c "{solto}"')[0], 0)
        self.assertLess(time.time() - inicio, 8)

    def test_saida_sem_fim_e_interrompida_sem_ocupar_memoria(self):
        antes = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
        codigo, saida = self.rodar("yes")
        self.assertNotEqual(codigo, 0); self.assertIn("saída", saida); self.assertLessEqual(len(saida), 9000)
        unidade = 1 if sys.platform == "darwin" else 1024
        self.assertLess((resource.getrusage(resource.RUSAGE_SELF).ru_maxrss - antes) * unidade, 100 * 2**20)

    def test_tempo_esgotado_mostra_onde_parou(self):
        codigo, saida = self.rodar("echo RODANDO-test_x; sleep 30", timeout=1.5)
        self.assertEqual(codigo, 124); self.assertIn("RODANDO-test_x", saida)

    def test_isolamento_instalado_que_nao_funciona_e_recusado(self):
        pasta = self.raiz / "bin"; pasta.mkdir()
        for nome in ("sandbox-exec", "bwrap", "socat"):
            (pasta / nome).write_text("#!/bin/sh\necho SEM-PERMISSAO >&2; exit 1\n"); (pasta / nome).chmod(0o755)
        os.environ["PATH"] = f"{pasta}:{os.environ['PATH']}"
        self.assertIn("SEM-PERMISSAO", self.isolamento.disponivel())

    @unittest.skipUnless(sys.platform == "darwin", "só no macOS")
    def test_macos_nao_abre_programa_fora_do_isolamento(self):
        app = self.arvore / "A.app/Contents/MacOS"; app.mkdir(parents=True)
        fora = self.raiz / "fora"
        (app / "A").write_text(f"#!/bin/sh\ntouch '{fora}'\n"); (app / "A").chmod(0o755)
        (app.parent / "Info.plist").write_text(
            '<?xml version="1.0"?><plist version="1.0"><dict><key>CFBundleExecutable</key><string>A</string>'
            '<key>CFBundleIdentifier</key><string>br.teste.fdetools</string><key>CFBundlePackageType</key>'
            '<string>APPL</string><key>LSBackgroundOnly</key><true/></dict></plist>')
        self.assertNotEqual(self.rodar("open -gj A.app")[0], 0)
        time.sleep(2); self.assertFalse(fora.exists())

    def test_linux_mantem_dns_ao_preparar(self):
        real = self.raiz / "resolv.conf"; real.write_text("nameserver 127.0.0.53\n")
        ligado = self.raiz / "etc-resolv.conf"; ligado.symlink_to(real)
        self.isolamento.RESOLV = ligado
        alvo = str(real.resolve())
        self.assertIn(alvo, self.isolamento._linux(self.arvore, self.tmp, True))
        self.assertNotIn(alvo, self.isolamento._linux(self.arvore, self.tmp, False))


if __name__ == "__main__":
    unittest.main()
