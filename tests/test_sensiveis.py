import sys, time, unittest
from apoio import PACOTE
from exemplos import AWS, CARTAO, CHAVES, CORPO, CPF, CPF2, PRIVADA

sys.path.insert(0, str(PACOTE / "fdetools/motor"))
from sensiveis import abrir, achar, descrever, mascarar


def tipos(texto, **k):
    return [a.tipo for a in achar(texto, **k)]


class TestAchar(unittest.TestCase):
    def test_acha_cada_chave_no_meio_de_um_texto(self):
        for tipo, valores in CHAVES.items():
            for v in valores:
                for texto in (v, f'token="{v}",', f"x: {v}\n"):
                    self.assertEqual(tipos(texto), [tipo], texto)

    def test_acha_segredo_da_aws_pelo_nome(self):
        for texto in (f"aws_secret_access_key = {CORPO}", f'"SecretAccessKey": "{CORPO}"', f"AWS_SECRET_ACCESS_KEY='{CORPO}'"):
            self.assertEqual(tipos(texto), ["chave da AWS"], texto)

    def test_acha_chave_privada_inteira_cortada_ou_em_json(self):
        for texto in (PRIVADA, PRIVADA[:150], '{"k": "' + PRIVADA.replace("\n", "\\n") + '"}', PRIVADA.replace("RSA ", "")):
            self.assertEqual(tipos(texto), ["chave privada"], texto)

    def test_acha_senha_em_url(self):
        for texto in ("postgres://app:s3nh4F0rte@db.cliente.com/x", "redis://:s3nh4F0rte@10.0.0.1", "https://u:p%40ss1@h.com",
                      "postgres://app:app@db.cliente.com", "postgres://app:postgres@db.cliente.com"):
            self.assertEqual(tipos(texto), ["senha em URL"], texto)

    def test_ignora_exemplos_e_variaveis(self):
        for texto in ("AKIAIOSFODNN7EXAMPLE", "ghp_" + "x" * 36, "sk-" + "nome-de-classe-css-bem-comprido-aqui-sim",
                      "postgres://app:${SENHA}@db.com", "postgres://$user:$pass@db.com", "postgres://u:{senha}@db.com",
                      "postgres://usuario:senha@host.com", "postgres://user:password@host.com", "postgres://u:***@h.com",
                      "postgres://postgres:postgres@localhost:5432", "mysql://app:app@db:3306/x", "http://h.com:8080/a@b",
                      'if "-----BEGIN PRIVATE KEY-----" in texto: pass', "https://h.com/x?a=1:2@3"):
            self.assertEqual(tipos(texto), [], texto)

    def test_acha_cpf_valido_e_cartao(self):
        self.assertEqual(tipos(f"cliente {CPF}."), ["CPF"])
        for texto in ("cpf=52998224725", '"cpf_cliente": "52998224725"', "CPF do titular: 529982247-25", "/cpf/52998224725"):
            self.assertEqual(tipos(texto), ["CPF"], texto)
        self.assertEqual(tipos(f"pedido 15-{CPF}"), ["CPF"])
        junto = CARTAO.replace(" ", "")
        for texto in (f"pago com {CARTAO}", f"nº{CARTAO}", CARTAO.replace(" ", "-"), "3782 822463 10005", f"cartão: {junto}", f'"card_number":"{junto}"'):
            self.assertEqual(tipos(texto), ["cartão"], texto)

    def test_acha_depois_de_quebra_escapada_cor_ou_codigo_de_url(self):
        casos = [(v, tipo) for tipo, vs in CHAVES.items() for v in vs] + [
            ("postgres://app:s3nh4F0rte@db.com", "senha em URL"), (CARTAO, "cartão"), (CPF, "CPF")]
        for valor, tipo in casos:
            for antes in ("erro\\n", "x\\t", "\x1b[32m", "\\u001b[1;31m", "\x1b[m", "a%3D"):
                texto = f'{{"msg":"{antes}{valor}\\n"}}'
                self.assertEqual(tipos(texto), [tipo], texto)
                self.assertNotIn(valor, mascarar([texto])[0][0])

    def test_acha_outros_nomes_do_segredo_da_aws_e_app_do_slack(self):
        for texto in (f"aws_secret_key = {CORPO}", f"Secret access key: {CORPO}"):
            self.assertEqual(tipos(texto), ["chave da AWS"], texto)
        self.assertEqual(tipos("xapp-" + "1-A0123-" + CORPO), ["chave do Slack"])

    def test_senha_em_url_com_arroba_ou_barra(self):
        for senha in ("Ab@cd!Xy9", "Minh@Senha2024", "Ab/cd9xK2", "a#b?c1"):
            t = f"mysql://app:{senha}@db.cliente.com/x"
            self.assertEqual(mascarar([t])[0], ["mysql://app:[SENHA-1]@db.cliente.com/x"], senha)
        self.assertEqual(mascarar(["redis://:Ab1@h1.com/0,redis://:Cd2@h2.com/0"])[0], ["redis://:[SENHA-1]@h1.com/0,redis://:[SENHA-2]@h2.com/0"])

    def test_ignora_variaveis_exemplos_locais_e_portas(self):
        for texto in ("postgres://u:#{senha}@h.com", "postgres://u:%v@h.com", "postgres://u:$DbPass@h.com", "postgres://u:%PASS%@h.com",
                      "postgres://app:postgres@localhost", "postgres://postgres:mysecretpassword@localhost:5432", "x://user:your_password@h.com",
                      "x://user:REDACTED@h.com", "http://app.x.com:8080?email=ana@x.com", "http://h.com:80,ana@x.com",
                      '{"m":"http://h.com:80\\nana@x.com"}', "postgres://root:root@db:5432"):
            self.assertEqual(tipos(texto), [], texto)

    def test_nota_fiscal_e_ids_longos_nao_sao_cartao(self):
        import random
        sorteio = random.Random(1)
        for _ in range(3000):
            chave = "35" + "".join(sorteio.choices("0123456789", k=42))
            texto = " ".join(chave[i:i + 4] for i in range(0, 44, 4)) + f" id={chave[:16]} {chave}"
            self.assertEqual(tipos(texto), [], texto)

    def test_ignora_numeros_parecidos(self):
        for texto in ("529.982.247-26", "111.111.111-11", "pedido 52998224725", "cpf: 12345678900", "4539 1488 0343 6468",
                      "1700000000000000", "id-4539148803436467-x", "4539148803436467", "a4539148803436467", "0.4539148803436467",
                      "11.222.333/0001-81", "(71) 99999-8888", "ana@cliente.com"):
            self.assertEqual(tipos(texto), [], texto)

    def test_email_so_quando_pedido(self):
        self.assertEqual(tipos("ana@cliente.com", emails=True), ["e-mail"])

    def test_informa_a_linha_e_nao_mostra_o_valor(self):
        achados = achar(f"a\nb {CPF}\n\n{AWS} {CPF}")
        self.assertEqual([(a.linha, a.tipo) for a in achados], [(2, "CPF"), (4, "chave da AWS"), (4, "CPF")])
        self.assertNotIn("529", repr(achados)); self.assertNotIn(AWS, repr(achados))

    def test_linhas_enormes_nao_travam(self):
        for pedaco in ("a", "a.", "1", "1 ", "a-b:", "cpf", "sk-", "-----BEGIN PRIVATE KEY-----", "a://b:", "a@", "4539 "):
            inicio = time.process_time()
            achar(pedaco * (3_000_000 // len(pedaco)), emails=True)
            self.assertLess(time.process_time() - inicio, 8, pedaco)


class TestMascarar(unittest.TestCase):
    def test_mesmo_valor_mesmo_marcador_em_todos_os_textos(self):
        textos, contagem = mascarar([f"veja {CPF}", f"cpf=52998224725 e {CPF2}; id 52998224725"])
        self.assertEqual(textos, ["veja [CPF-1]", "cpf=[CPF-1] e [CPF-2]; id [CPF-1]"])
        self.assertEqual(contagem, {"CPF": 4})

    def test_troca_cada_tipo_e_preserva_o_resto(self):
        texto = f"a {AWS}\r\npostgres://app:s3nh4F0rte@db.com/x\nana@cliente.com {CARTAO}\n{PRIVADA}\nfim"
        self.assertEqual(mascarar([texto])[0], [
            "a [CHAVE-1]\r\npostgres://app:[SENHA-1]@db.com/x\n[EMAIL-1] [CARTAO-1]\n[CHAVE-2]\nfim"])

    def test_segredo_repetido_sem_o_contexto_tambem_sai(self):
        t = mascarar([f"aws_secret_access_key={CORPO}\nusando {CORPO}\nredis://:s3nh4F0rte@h.com s3nh4F0rte"])[0][0]
        self.assertEqual(t, "aws_secret_access_key=[CHAVE-1]\nusando [CHAVE-1]\nredis://:[SENHA-1]@h.com [SENHA-1]")

    def test_versoes_de_pacote_e_imagens_nao_sao_email(self):
        t = "lodash@4.17.21 react-dom@18.2.0 logo@2x.png"
        self.assertEqual(mascarar([t])[0], [t])

    def test_email_depois_de_quebra_escapada(self):
        self.assertEqual(mascarar(['"oi\\nana@x.com e ana@x.com"'])[0], ['"oi\\n[EMAIL-1] e [EMAIL-1]"'])

    def test_senha_que_e_palavra_comum_nao_troca_o_resto(self):
        t = "postgresql://app:postgres@db.cliente.com/x usa postgresql e postgres"
        self.assertEqual(mascarar([t])[0], [t.replace(":postgres@", ":[SENHA-1]@")])

    def test_numeracao_segue_os_marcadores_que_ja_estao_no_texto(self):
        self.assertEqual(mascarar(["[CPF-3] pagou", f"{CPF} nao"])[0], ["[CPF-3] pagou", "[CPF-4] nao"])

    def test_chave_cortada_nao_leva_o_texto_seguinte(self):
        t = mascarar([PRIVADA.split("\n-----END")[0] + "\npedido criado com sucesso\nfim"])[0][0]
        self.assertEqual(t, "[CHAVE-1]\npedido criado com sucesso\nfim")

    def test_muitas_chaves_diferentes_nao_travam(self):
        import random
        sorteio = random.Random(1)
        t = "\n".join("AKIA" + "".join(sorteio.choices("ABCDEFGHJKLMNPQRSTUVWXYZ234567", k=16)) + " x" * 300 for _ in range(4000))
        inicio = time.process_time(); mascarar([t])
        self.assertLess(time.process_time() - inicio, 8)

    def test_nada_sobra_depois_de_mascarar(self):
        tudo = "\n".join([v for vs in CHAVES.values() for v in vs] + [PRIVADA, CPF, CARTAO, "redis://:s3nh4F0rte@h.com", "a@b.com"])
        self.assertEqual(achar(mascarar([tudo])[0][0], emails=True), [])


class TestTextos(unittest.TestCase):
    def test_abre_textos_e_devolve_os_mesmos_bytes(self):
        for cod in ("utf-8", "utf-8-sig", "latin-1", "utf-16"):
            dados = "ação\r\nx".encode(cod)
            texto, usada = abrir(dados)
            self.assertIn("ação", texto); self.assertEqual(texto.encode(usada), dados)

    def test_recusa_o_que_nao_e_texto(self):
        for dados in (b"\x89PNG\r\n\x1a\n\0\0", b"%PDF-1.7\nabc", b"\x1f\x8b\x08abc", b"PK\x03\x04abc", b"\xff\xfea"):
            self.assertIsNone(abrir(dados), dados)

    def test_descreve_por_tipo_sem_listar_todas_as_linhas(self):
        linhas = descrever("app.log", achar(f"{CPF}\n" * 33 + f"{AWS} {AWS}"))
        self.assertEqual(linhas, ["app.log, linhas 1, 2 e mais 31: CPF", "app.log, linha 34: chave da AWS"])
        self.assertEqual(descrever("a", achar(f"{CPF}\n{CPF}")), ["a, linhas 1 e 2: CPF"])


if __name__ == "__main__":
    unittest.main()
