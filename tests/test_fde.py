import unittest
from apoio import ComWorkspace


class TestClientes(ComWorkspace):
    def test_novo_cria_a_pasta_a_partir_do_modelo(self):
        self.fde("novo", "acme", "--nome", "Acme S.A.")
        self.assertIn("Acme S.A.", (self.raiz / "clientes/acme/projeto.md").read_text())

    def test_primeiro_cliente_vira_o_ativo(self):
        self.fde("novo", "acme")
        self.assertEqual(self.fde("ativo").strip(), "acme")

    def test_novo_cliente_nao_troca_o_ativo(self):
        self.fde("novo", "acme"); self.fde("novo", "beta")
        self.assertEqual(self.fde("ativo").strip(), "acme")

    def test_novo_recusa_sobrescrever(self):
        self.fde("novo", "acme")
        self.assertIn("já existe", self.fde("novo", "acme", ok=False))

    def test_slug_nao_pode_sair_da_pasta(self):
        self.assertIn("inválido", self.fde("novo", "../fora", ok=False))

    def test_usar_troca_o_ativo(self):
        self.fde("novo", "acme"); self.fde("novo", "beta"); self.fde("usar", "beta")
        self.assertEqual(self.fde("ativo").strip(), "beta")

    def test_usar_recusa_cliente_inexistente(self):
        self.assertIn("não existe", self.fde("usar", "nada", ok=False))

    def test_variavel_de_ambiente_fixa_o_cliente_da_sessao(self):
        self.fde("novo", "acme"); self.fde("novo", "beta")
        self.env["FDE_CLIENTE"] = "beta"
        self.assertEqual(self.fde("ativo").strip(), "beta")
        self.assertIn("FDE_CLIENTE", self.fde("usar", "acme", ok=False))

    def test_sem_cliente_ativo_a_acao_falha(self):
        self.assertIn("Nenhum cliente ativo", self.fde("acao", "add", "x", ok=False))


class TestRegistros(ComWorkspace):
    def setUp(self):
        super().setUp()
        self.fde("novo", "acme")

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
        arq = self.raiz / "clientes/acme/acoes.md"
        arq.write_text(arq.read_text() + "- [ ] ligar para o João\n")
        self.assertIn("ligar para o João", self.fde("resumo"))

    def test_decisao_guarda_motivo_e_quem_decidiu(self):
        self.fde("decisao", "Usar Postgres", "--motivo", "já operam", "--quem", "Ana")
        texto = (self.raiz / "clientes/acme/decisoes.md").read_text()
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

    def test_lista_mostra_contagens_sem_vazar_conteudo(self):
        self.fde("acao", "add", "segredo do projeto", "--prazo", "2026-01-01")
        s = self.fde("lista", "--hoje", "2026-01-10")
        self.assertIn("1 abertas, 1 atrasadas", s)
        self.assertNotIn("segredo", s)


if __name__ == "__main__":
    unittest.main()
