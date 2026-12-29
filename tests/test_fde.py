import subprocess
import sys
import unittest
from apoio import ComWorkspace


class TestProjeto(ComWorkspace):
    def tem_codigo(self):
        r = subprocess.run([sys.executable, "-c", "import nucleo; print(nucleo.tem_codigo())"],
                           cwd=self.base / "motor", capture_output=True, text=True)
        return r.stdout.strip()

    def test_tem_codigo_ignora_o_proprio_fdetools(self):
        (self.raiz / ".git").mkdir()
        (self.raiz / ".git/HEAD").write_text("x")
        (self.raiz / "vazia").mkdir()
        self.assertEqual(self.tem_codigo(), "False")
        (self.raiz / "src").mkdir()
        (self.raiz / "src/a.py").write_text("x")
        self.assertEqual(self.tem_codigo(), "True")

    def test_comando_novo_nao_existe_mais(self):
        r = subprocess.run([str(self.base / "fde"), "novo", "acme"], capture_output=True, text=True)
        self.assertEqual(r.returncode, 2)

    def test_inicio_de_sessao_imprime_regras_e_resumo(self):
        self.fde("acao", "add", "ligar")
        s = self.fde("sessao")
        self.assertIn("Nada sai sem aprovação", s)
        self.assertIn("ligar", s)


class TestRegistros(ComWorkspace):
    def test_acoes_recebem_ids_sequenciais(self):
        self.assertIn("A-001", self.fde("acao", "add", "um"))
        self.assertIn("A-002", self.fde("acao", "add", "dois"))

    def test_barra_vertical_e_quebra_de_linha_nao_corrompem_a_acao(self):
        self.fde("acao", "add", "a | b\nc", "--dono", "Ana|Bia")
        self.fde("acao", "add", "outra")
        saida = self.fde("acao", "lista")
        self.assertIn("a / b c", saida)
        self.assertIn("Ana/Bia", saida)
        self.assertIn("A-002", saida)

    def test_prazo_invalido_e_recusado(self):
        self.assertIn("AAAA-MM-DD", self.fde("acao", "add", "x", "--prazo", "sexta", ok=False))

    def test_acao_feita_sai_da_lista(self):
        self.fde("acao", "add", "enviar proposta")
        self.fde("acao", "feita", "A-001")
        self.assertNotIn("enviar proposta", self.fde("acao", "lista"))

    def test_concluir_acao_desconhecida_falha(self):
        self.assertIn("A-099", self.fde("acao", "feita", "A-099", ok=False))

    def test_linha_editada_a_mao_e_ilegivel_gera_aviso(self):
        arq = self.registros / "acoes.md"
        arq.write_text(arq.read_text() + "- [ ] ligar para o João\n")
        self.assertIn("ligar para o João", self.fde("resumo"))

    def test_decisao_guarda_motivo_e_quem_decidiu(self):
        self.fde("decisao", "Usar Postgres", "--motivo", "já operam", "--quem", "Ana")
        texto = (self.registros / "decisoes.md").read_text()
        for parte in ("D-001", "Usar Postgres", "já operam", "Ana"):
            self.assertIn(parte, texto)

    def test_resumo_separa_atrasadas_hoje_e_proximas(self):
        for texto, prazo in (("velha", "2026-01-09"), ("agora", "2026-01-10"),
                             ("logo", "2026-01-17"), ("longe", "2026-03-01")):
            self.fde("acao", "add", texto, "--prazo", prazo)
        self.fde("acao", "add", "solta")
        s = self.fde("resumo", "--hoje", "2026-01-10")
        ordem = ["ATRASADAS", "velha", "HOJE", "agora", "PRÓXIMOS 7 DIAS", "logo",
                 "DEPOIS", "longe", "SEM PRAZO", "solta"]
        posicoes = [s.index(p) for p in ordem]
        self.assertEqual(posicoes, sorted(posicoes))


if __name__ == "__main__":
    unittest.main()
