import json, unittest
from apoio_construcao import ComConstrucao, faz, teste
from exemplos import AWS, CHAVES, CPF

OUTRA = CHAVES["chave do GitHub"][0]


def com(valor, n=1, **k):
    return {"arquivos": {f"m{n}.py": f"V = 1\nK = '{valor}'\n", f"testes/test_m{n}.py": teste(f"m{n}")}, **k}


class TestSensiveisNoCommit(ComConstrucao):
    def s(self, *args, **k):
        saida = super().s(*args, **k)
        self.assertNotIn(AWS, saida); self.assertNotIn(OUTRA, saida)
        return saida

    def tudo(self):
        """O que o motor gravou e o que pediu aos agentes."""
        return "\n".join(p.read_text() for p in self.exec.rglob("*") if p.is_file()) + json.dumps(
            [c["pedido"] for c in self.chamadas().values()])

    def relatorio(self):
        return sorted((self.exec / "construir").glob("v*.md"))[-1].read_text()

    def test_chave_volta_ao_programador_antes_de_testar_e_revisar(self):
        s = self.comecar({"construir-t1": [com(AWS), faz(1)]}, tarefas=1)
        self.assertIn("dados sensíveis", s)
        pedido = self.chamadas("construir-t1")[1]["pedido"]
        self.assertIn("m1.py, linha 2: chave da AWS", pedido)
        self.assertEqual(self.quantas("construir-t1-revisao"), 1)
        self.assertNotIn(AWS, self.tudo())
        self.assertNotIn(AWS, self.git("log", "-p", self.branch))

    def test_insistir_para_e_ensina_a_liberar(self):
        s = self.comecar({"construir-t1": [com(AWS)]}, tarefas=1)
        self.assertEqual((self.quantas("construir-t1"), self.quantas("construir-t1-revisao")), (3, 0))
        self.assertIn("--aceitar-sensiveis", s)
        self.assertNotIn(AWS, self.tudo())

    def test_liberar_segue_sem_programar_de_novo_e_avisa_no_relatorio(self):
        self.comecar({"construir-t1": [com(AWS)]}, tarefas=1)
        s = self.s("continuar", "--aceitar-sensiveis")
        self.assertIn("Receber?", s)
        self.assertEqual(self.quantas("construir-t1"), 3)
        self.assertIn(AWS, self.git("show", f"{self.branch}:m1.py"))
        self.assertIn("m1.py, linha 2: chave da AWS", self.relatorio())
        self.assertEqual(self.progresso()["refs"], [])
        self.assertNotIn(AWS, self.relatorio() + json.dumps(self.progresso()))

    def test_liberar_um_achado_nao_libera_outro(self):
        self.comecar({"construir-t1": [com(AWS)], "construir-t2": [com(OUTRA, 2)]}, tarefas=2)
        s = self.s("continuar", "--aceitar-sensiveis")
        self.assertIn("A tarefa 2", s)
        self.assertNotIn(OUTRA, self.git("log", "-p", self.branch))

    def test_liberar_com_recado_chama_o_programador(self):
        self.comecar({"construir-t1": [com(AWS)]}, tarefas=1)
        self.s("continuar", "--aceitar-sensiveis", "--orientacao", "RECADO")
        pedidos = self.chamadas("construir-t1")
        self.assertEqual(len(pedidos), 4)
        self.assertIn("RECADO", pedidos[3]["pedido"])
        self.assertNotIn("chave da AWS", pedidos[3]["pedido"])

    def test_liberar_sem_nada_barrado_e_recusado(self):
        self.comecar({"construir-t1": [{"arquivos": {"testes/test_m1.py": "x = ("}}]}, tarefas=1)
        self.assertIn("aceitar", self.s("continuar", "--aceitar-sensiveis", ok=False))

    def test_liberar_depois_de_perder_a_copia_programa_de_novo(self):
        import shutil
        self.comecar({"construir-t1": [com(AWS)]}, tarefas=1)
        shutil.rmtree(self.arvore)
        self.assertIn("Receber?", self.s("continuar", "--aceitar-sensiveis"))
        self.assertEqual(self.quantas("construir-t1"), 4)

    def test_chave_que_ja_existia_nao_barra_nem_ao_mudar_de_arquivo(self):
        (self.raiz / "antigo.py").write_text(f"K = '{AWS}'\n")
        self.git("add", "antigo.py"); self.git("commit", "-qm", "antigo")
        self.comecar({"construir-t1": [com(AWS, comandos=["rm antigo.py"])]}, tarefas=1)
        self.assertEqual(self.quantas("construir-t1"), 1)
        self.assertEqual(self.progresso()["tarefas"][0]["situacao"], "pronta")

    def test_cpf_so_avisa_no_relatorio(self):
        self.comecar({"construir-t1": [com(CPF)]}, tarefas=1)
        self.assertEqual(self.quantas("construir-t1"), 1)
        self.assertIn("m1.py, linha 2: CPF", self.relatorio())
        self.assertNotIn(CPF, self.relatorio())

    def test_arquivo_com_nome_estranho_binario_ou_link(self):
        faz_estranho = com("x", comandos=["printf 'K=%s' '" + AWS + "' > 'pasta ç \"a\".txt'", "printf '\\0abc' > b.bin",
                                          f"ln -s /nada/{AWS} link"])
        self.comecar({"construir-t1": [faz_estranho, faz(1, comandos=["rm pasta* link"])]}, tarefas=1)
        pedido = self.chamadas("construir-t1")[1]["pedido"]
        self.assertIn('pasta ç "a".txt, linha 1: chave da AWS', pedido)
        self.assertIn("link, linha 1: chave da AWS", pedido)

    def test_relatorio_sem_achados_nao_tem_a_secao(self):
        self.comecar(tarefas=1)
        self.assertNotIn("Dados sensíveis", self.relatorio())


if __name__ == "__main__":
    unittest.main()
