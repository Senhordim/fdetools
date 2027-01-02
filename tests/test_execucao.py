import json, os, signal, subprocess, sys, tempfile, unittest
from datetime import date
from pathlib import Path
from unittest import mock
from apoio import PACOTE

sys.path.insert(0, str(PACOTE / "fdetools/motor"))
import execucao
from execucao import Execucao
from nucleo import Erro

DEF = {"nome": "T", "limite_usd": 5, "passos": [
    {"id": "escopo", "agente": "x", "depende": []},
    {"id": "ok", "checkpoint": "?", "depende": ["escopo"], "publica": {"escopo": "escopo.md"}}]}


class TestExecucao(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory(); self.addCleanup(tmp.cleanup)
        self.tmp = Path(tmp.name)
        for nome, valor in (("EXECUCOES", self.tmp / "execucoes"), ("REGISTROS", self.tmp / "registros")):
            p = mock.patch.object(execucao, nome, valor); p.start(); self.addCleanup(p.stop)
        self.d = json.loads(json.dumps(DEF))

    def criar(self, anexos=()):
        return Execucao.criar("teste", self.d, "pedido", 5, execucao.ler_anexos(anexos))

    def test_criar_copia_a_definicao(self):
        e = self.criar()
        self.d["passos"].clear()
        self.assertEqual(len(Execucao.abrir(e.pasta).definicao["passos"]), 2)

    def test_duas_execucoes_no_mesmo_minuto_tem_ids_distintos(self):
        with mock.patch.object(execucao, "agora") as a:
            a.return_value = execucao.datetime(2026, 12, 28, 14, 30)
            self.assertEqual(self.criar().estado["id"], "2026-12-28-1430-teste")
            self.assertEqual(self.criar().estado["id"], "2026-12-28-1430-teste-2")

    def test_versoes_sao_preservadas(self):
        e = self.criar()
        self.assertIsNone(e.caminho_saida("escopo"))
        e.gravar_saida("escopo", "um"); e.gravar_saida("escopo", "dois")
        self.assertEqual((e.pasta / "escopo/v1.md").read_text(), "um\n")
        self.assertEqual(e.caminho_saida("escopo"), e.pasta / "escopo/v2.md")

    def test_salvar_e_atomico(self):
        e = self.criar()
        e.estado["entrada"] = "outra"
        with mock.patch.object(execucao.os, "replace", side_effect=OSError), self.assertRaises(OSError):
            e.salvar()
        self.assertEqual(Execucao.abrir(e.pasta).estado["entrada"], "pedido")

    def test_trava_devolve_passo_rodando_para_pendente(self):
        e = self.criar()
        e.estado["passos"]["escopo"]["situacao"] = "rodando"; e.salvar()
        with e.trava():
            self.assertEqual(e.estado["passos"]["escopo"]["situacao"], "pendente")

    def test_trava_rele_o_estado(self):
        velha = self.criar(); nova = Execucao.abrir(velha.pasta)
        with nova.trava():
            nova.estado["situacao"] = "cancelada"; nova.salvar()
        with velha.trava():
            self.assertEqual(velha.estado["situacao"], "cancelada")

    def segurar(self, e):
        p = subprocess.Popen([sys.executable, "-c",
            "import sys,time; sys.path.insert(0, sys.argv[1]); from pathlib import Path\n"
            "from execucao import Execucao\n"
            "with Execucao.abrir(Path(sys.argv[2])).trava(): print('ok', flush=True); time.sleep(60)",
            str(PACOTE / "fdetools/motor"), str(e.pasta)], stdout=subprocess.PIPE, text=True)
        self.addCleanup(p.stdout.close); self.addCleanup(p.wait); self.addCleanup(p.kill)
        p.stdout.readline()
        return p

    def test_trava_impede_segundo_motor(self):
        e = self.criar(); p = self.segurar(e)
        with self.assertRaisesRegex(Erro, str(p.pid)):
            with e.trava():
                pass

    def test_trava_some_quando_o_processo_morre(self):
        e = self.criar(); p = self.segurar(e)
        os.kill(p.pid, signal.SIGKILL); p.wait()
        with e.trava():
            pass

    def test_edicao_manual_e_detectada(self):
        e = self.criar(); e.gravar_saida("escopo", "um")
        self.assertFalse(e.mudou_desde_revisao("escopo"))
        e.caminho_saida("escopo").write_text("editado")
        self.assertTrue(e.mudou_desde_revisao("escopo"))

    def test_publicar_preserva_o_antigo(self):
        e = self.criar(); docs = self.tmp / "registros/documentos"; hoje = date.today()
        for texto in ("um", "dois", "tres"):
            e.gravar_saida("escopo", texto); e.publicar("escopo", "escopo.md")
        self.assertEqual((docs / "escopo.md").read_text(), "tres\n")
        self.assertEqual((docs / f"escopo-{hoje}.md").read_text(), "um\n")
        self.assertEqual((docs / f"escopo-{hoje}-2.md").read_text(), "dois\n")

    def test_publicar_de_novo_o_mesmo_texto_nao_cria_copia(self):
        e = self.criar(); e.gravar_saida("escopo", "um")
        e.publicar("escopo", "escopo.md"); e.publicar("escopo", "escopo.md")
        self.assertEqual(len(list((self.tmp / "registros/documentos").iterdir())), 1)

    def test_anexos_com_mesmo_nome_nao_se_sobrescrevem(self):
        for d in ("a", "b"):
            (self.tmp / d).mkdir(); (self.tmp / d / "app.log").write_text(d)
        e = self.criar([str(self.tmp / "a/app.log"), str(self.tmp / "b/app.log")])
        self.assertEqual((e.pasta / "anexos/app.log").read_text(), "a")
        self.assertEqual((e.pasta / "anexos/app-2.log").read_text(), "b")

    def test_anexo_inexistente_nao_cria_execucao(self):
        with self.assertRaisesRegex(Erro, "nada.log"):
            self.criar(["nada.log"])
        self.assertEqual(Execucao.pendentes(), [])

    def test_pendentes_ignora_terminadas(self):
        a, b, c = self.criar(), self.criar(), self.criar()
        for e, s in ((a, "concluida"), (b, "cancelada")):
            e.estado["situacao"] = s; e.salvar()
        self.assertEqual([e.pasta for e in Execucao.pendentes()], [c.pasta])

    def test_execucao_corrompida_nao_esconde_as_outras(self):
        a, b = self.criar(), self.criar()
        (a.pasta / "estado.json").write_text("{")
        self.assertEqual([e.pasta for e in Execucao.pendentes()], [b.pasta])
        with self.assertRaisesRegex(Erro, "corrompidos"):
            Execucao.abrir(a.pasta)

    def test_custo_soma_os_passos(self):
        e = self.criar()
        e.estado["passos"]["escopo"]["custo_usd"] = 1.5
        self.assertEqual(e.custo(), 1.5)


if __name__ == "__main__":
    unittest.main()
