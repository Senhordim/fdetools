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


class TestAcessos(ComWorkspace):
    CABECALHO = "| Sistema | Para que serve | Dono | Acesso | Desde | Dados pessoais |\n|---|---|---|---|---|---|\n"

    def resumo(self, linhas, cabecalho=CABECALHO):
        (self.registros / "projeto.md").write_text(f"# Projeto\n\n## Ambiente\n\n{cabecalho}{linhas}\n\n## Riscos\n| Risco | Dono |\n|---|---|\n| x | y |\n")
        return self.fde("resumo", "--hoje", "2027-01-17")

    def test_modelo_traz_a_tabela_vazia_e_nada_pendente(self):
        self.assertIn(self.CABECALHO, (self.registros / "projeto.md").read_text())
        s = self.fde("resumo")
        self.assertNotIn("ACESSOS", s); self.assertNotIn("ATENÇÃO", s)

    def test_mostra_so_os_pendentes_do_mais_antigo_ao_mais_novo(self):
        s = self.resumo("| CRM | Clientes | Bia | Pendente | 2027-01-16 | sim |\n| API | Entregas | Ana | pendente | 2027-01-05 | sim |\n"
                        "| Banco | x | Ana | aprovado | 2027-01-02 | sim |\n| Fila | x | | a confirmar | | |\n| ERP | x | | pendente | - | |")
        self.assertIn("ACESSOS PENDENTES\n  API  [Ana] há 12 dias\n  CRM  [Bia] há 1 dia\n  ERP  [dono a confirmar] sem data", s)
        for nome in ("Banco", "Fila", "ATENÇÃO"):
            self.assertNotIn(nome, s)
        self.assertIn("ACESSOS PENDENTES", self.fde("sessao"))

    def test_linha_fora_do_formato_vira_aviso(self):
        s = self.resumo("| API | x | Ana | talvez | 2027-01-05 | sim |\n| CRM | x | Ana | pendente | ontem | sim |\n| ERP | pendente |")
        self.assertIn("projeto.md", s)
        for nome in ("| API |", "| CRM |", "| ERP |"):
            self.assertIn(nome, s)
        self.assertNotIn("ACESSOS PENDENTES", s)

    def test_projeto_antigo_sem_a_tabela(self):
        self.assertNotIn("ACESSOS", self.resumo("", cabecalho=""))

    def test_colunas_em_outra_ordem_ou_com_outras_a_mais(self):
        s = self.resumo("| pendente | Ana | API \\| v2 | nota |", "| **Acesso** | Dono | Sistema | Notas |\n|:--|---|---|---|\n")
        self.assertIn("API | v2  [Ana] sem data", s)

    def test_celulas_vazias_sem_espaco(self):
        self.assertIn("API  [dono a confirmar] sem data", self.resumo("|API|||pendente|||"))

    def test_formas_comuns_de_escrever_a_tabela(self):
        s = self.resumo("| API | x | Ana | **pendente** | — |\n", self.CABECALHO.replace("Sistema", "Sistemas").replace("Acesso", "Acessos"))
        self.assertIn("API  [Ana] sem data", s); self.assertNotIn("ATENÇÃO", s)
        self.assertIn("API  [Ana] sem data", self.resumo("API | Ana | pendente", "Sistema | Dono | Acesso\n---|---|---\n"))

    def test_exemplos_em_comentario_ou_bloco_de_codigo_nao_contam(self):
        for abre, fecha in (("```\n", "\n```"), ("<!--\n", "\n-->")):
            self.assertNotIn("ACESSOS", self.resumo("| API | x | Ana | pendente | - | |" + fecha, abre + self.CABECALHO))

    def test_projeto_fora_de_utf8_nao_derruba_o_resumo(self):
        self.fde("acao", "add", "ligar")
        (self.registros / "projeto.md").write_bytes("# situação\n".encode("latin-1"))
        self.assertIn("ligar", self.fde("resumo")); self.assertIn("ligar", self.fde("sessao"))

    def test_data_no_futuro(self):
        self.assertIn("API  [Ana] desde 2027-02-01", self.resumo("| API | x | Ana | pendente | 2027-02-01 | |"))


if __name__ == "__main__":
    unittest.main()
