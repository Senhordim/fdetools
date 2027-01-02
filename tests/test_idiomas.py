import ast, json, re, unittest
from datetime import date, timedelta

from apoio import PACOTE, ComWorkspace

MOTOR = PACOTE / "fdetools/motor"
IDIOMAS = PACOTE / "idiomas"
CPF, CARTAO = "529.982.247-25", "4111 1111 1111 1111"
AWS = "AKIA" + "Q3EGR7T2WX5Z8B4N"


def campos(texto):
    return sorted(re.findall(r"\{[^{}]*\}", texto))


def chamadas_tr():
    for f in sorted(MOTOR.glob("*.py")):
        for n in ast.walk(ast.parse(f.read_text())):
            if isinstance(n, ast.Call) and isinstance(n.func, ast.Name) and n.func.id == "tr":
                yield f.name, n


class TestCatalogo(unittest.TestCase):
    def setUp(self):
        self.en = json.loads((MOTOR / "en.json").read_text())

    def test_toda_mensagem_do_motor_tem_ingles(self):
        usadas = {n.args[0].value for _, n in chamadas_tr() if isinstance(n.args[0], ast.Constant)}
        tipos = set(re.findall(r'_regra\("([^"]+)"', (MOTOR / "sensiveis.py").read_text()))
        self.assertEqual(usadas | tipos, set(self.en["motor"]))

    def test_toda_mensagem_do_board_tem_ingles(self):
        html = (MOTOR / "board.html").read_text()
        usadas = {m.replace("\\'", "'") for m in re.findall(r"\b(?:t|partes)\('((?:[^'\\]|\\.)*)'", html)}
        for nome in ("PASSO", "SITUACAO", "AVISO", "FASE", "MARCA"):
            corpo = re.search(rf"const {nome} = \{{(.*?)\n\}};", html, re.S).group(1)
            usadas |= {m for m in re.findall(r"'([^']*)'", corpo) if re.search("[a-zà-ú]{2}", m)}
        usadas -= {"pede", "erro"}  # classes de estilo
        self.assertEqual(usadas, set(self.en["board"]))

    def test_mesmos_campos_nos_dois_idiomas(self):
        for parte in self.en.values():
            for pt, en in parte.items():
                with self.subTest(pt):
                    self.assertEqual(campos(pt), campos(en))
                    self.assertEqual((pt[:1].isspace(), pt[-1:].isspace()), (en[:1].isspace(), en[-1:].isspace()))

    def test_os_campos_da_chamada_sao_os_do_texto(self):
        for arquivo, n in chamadas_tr():
            if isinstance(n.args[0], ast.Constant) and all(k.arg for k in n.keywords):
                nomes = {re.split("[!:]", c[1:-1])[0] for c in campos(n.args[0].value)} if n.keywords else set()
                with self.subTest(f"{arquivo}:{n.lineno}"):
                    self.assertEqual({k.arg for k in n.keywords}, nomes)

    def test_nenhum_texto_acentuado_fora_do_tr(self):
        permitidos = {"cartão", "–", "—"}
        for f in sorted(MOTOR.glob("*.py")):
            arvore = ast.parse(f.read_text())
            pular = {id(n.body[0].value) for n in ast.walk(arvore)
                     if isinstance(n, (ast.Module, ast.FunctionDef, ast.ClassDef)) and n.body and isinstance(n.body[0], ast.Expr)}
            for n in ast.walk(arvore):
                if isinstance(n, ast.Call) and ast.unparse(n.func) in ("tr", "_regra", "re.compile"):
                    pular |= {id(x) for x in ast.walk(n)}
            for n in ast.walk(arvore):
                if isinstance(n, ast.Constant) and isinstance(n.value, str) and id(n) not in pular and n.value not in permitidos:
                    self.assertNotRegex(n.value, "[à-úÀ-Ú]", f"{f.name}:{n.lineno}")


class TestTextos(unittest.TestCase):
    def arquivos(self, idioma):
        return {str(p.relative_to(IDIOMAS / idioma)) for p in (IDIOMAS / idioma).rglob("*") if p.is_file() and p.name != ".DS_Store"}

    def test_mesmos_arquivos_fora_os_passos(self):
        sem_passos = lambda i: {a for a in self.arquivos(i) if "/passos/" not in a}
        self.assertEqual(sem_passos("en"), sem_passos("pt-BR"))

    def test_squads_com_a_mesma_estrutura(self):
        for pt in sorted((IDIOMAS / "pt-BR/fdetools/squads").iterdir()):
            a, b = (json.loads((IDIOMAS / i / "fdetools/squads" / pt.name / "squad.json").read_text()) for i in ("pt-BR", "en"))
            ids = dict(zip((p["id"] for p in a["passos"]), (p["id"] for p in b["passos"])))
            livres = {"id", "checkpoint", "publica"}
            with self.subTest(pt.name):
                self.assertEqual((a["limite_usd"], a.get("codigo"), len(a["passos"])), (b["limite_usd"], b.get("codigo"), len(b["passos"])))
                for p, q in zip(a["passos"], b["passos"]):
                    self.assertEqual(set(p), set(q))
                    for c in set(p) - livres:
                        esperado = [ids[x] for x in p[c]] if c == "depende" else ids.get(p[c], p[c]) if c in ("revisa", "para_cada") else p[c]
                        self.assertEqual(q[c], esperado, f"{p['id']}.{c}")
                    self.assertEqual([ids[x] for x in p.get("publica", {})], list(q.get("publica", {})))

    def test_nenhum_nome_antigo_nos_textos(self):
        antigos = re.compile(
            r"fdetools/fde (?:resumo|acao|decisao|sessao)\b|\baction (?:feita|lista)\b|"
            r"\bsquad (?:lista|rodar|validar|aprovar|rejeitar|continuar|cancelar)\b|"
            r"--(?:dono|prazo|quem|origem|hoje|porta|sem-abrir|anexo|limite|resposta|motivo|orientacao|passo|mascarar|aceitar-sensiveis|compartilhar)\b|"
            r"/fde-(?:inicio|dia|reuniao|escopo|solucao|diagnostico|atualizacao)\b|"
            r"`(?:incidente|construcao|entrega)`")
        for p in IDIOMAS.rglob("*"):
            if p.is_file():
                with self.subTest(str(p.relative_to(IDIOMAS))):
                    self.assertIsNone(antigos.search(p.read_text()))

    def test_ingles_sem_portugues(self):
        comuns = re.compile(r"[ãõçâêôáéíóú]|\b(?:não|você|para|pessoa|projeto|uma|quando|arquivo)\b(?!\.md|_cada)", re.I)
        for p in (IDIOMAS / "en").rglob("*"):
            if p.is_file():
                texto = re.sub(r"`[^`\n]*`|para_cada", "", p.read_text()) if p.suffix == ".md" else p.read_text().replace("para_cada", "")
                with self.subTest(str(p.relative_to(IDIOMAS))):
                    achado = comuns.search(texto)
                    self.assertIsNone(achado, achado and texto[max(0, achado.start() - 40):achado.end() + 40])

    def test_comandos_citados_existem(self):
        for p in [*IDIOMAS.rglob("*.md")]:
            for sub in re.findall(r"\.fdetools/fde squad ([a-z]+)", p.read_text()):
                self.assertIn(sub, {"list", "validate", "run", "status", "continue", "approve", "reject", "cancel"}, p)
            for c in re.findall(r"\.fdetools/fde ([a-z]+)", p.read_text()):
                self.assertIn(c, {"summary", "action", "decision", "session", "board", "squad"}, p)


class TestEmIngles(ComWorkspace):
    IDIOMA = "en"

    def test_registros_e_resumo(self):
        hoje = date.today()
        self.assertIn("A-001 recorded", self.fde("action", "add", "Ask for VPN", "--owner", "Ana", "--due", str(hoje - timedelta(1)), "--source", "kickoff"))
        self.fde("action", "add", "No date")
        s = self.fde("summary")
        for parte in ("OVERDUE", "NO DUE DATE", "(source: kickoff)", "open actions: 2", "no due date"):
            self.assertIn(parte, s)
        self.fde("decision", "Use a queue", "--reason", "volume")
        d = (self.registros / "decisoes.md").read_text()
        for parte in ("**Reason:** volume", "**Decided by:** not provided"):
            self.assertIn(parte, d)
        self.assertIn("Invalid date: 'x'. Use YYYY-MM-DD.", self.fde("action", "add", "a", "--due", "x", ok=False))
        self.assertIn("Nothing leaves without approval", self.fde("session"))

    def test_tabela_de_acessos_em_ingles(self):
        desde = date.today() - timedelta(3)
        (self.registros / "projeto.md").write_text(
            f"| System | What for | Owner | Access | Since |\n|---|---|---|---|---|\n| VPN | all | Ana | pending | {desde} |\n"
            "| ERP | - | | pending | to be confirmed |\n| CRM | - | | to be confirmed | - |\n| Git | - | Bia | approved | - |\n| DB | - | Bia | denied | to be confirmed |\n")
        s = self.fde("summary")
        self.assertIn("VPN  [Ana] for 3 days", s)
        self.assertIn("ERP  [owner to be confirmed] no date", s)
        self.assertNotIn("WARNING", s)
        self.assertNotIn("Git", s)

    def test_tabela_em_portugues_vale_em_projeto_ingles(self):
        (self.registros / "projeto.md").write_text("| Sistema | Acesso |\n|---|---|\n| VPN | pendente |\n")
        self.assertIn("VPN", self.fde("summary"))

    def test_squad_de_ponta_a_ponta(self):
        self.claude_falso()
        s = self.fde("squad", "run", "incident", "checkout is down")
        self.assertIn("confirm-cause", s)
        self.assertIn("Approve:", s)
        pedido = self.chamadas("diagnosis")[0]["pedido"]
        for parte in ("# Your task", "# The person's request", "# Deliverable", "You do not write files"):
            self.assertIn(parte, pedido)
        self.assertNotRegex(pedido.replace(str(self.raiz), ""), "[ãõçâêôáéíóú]")
        self.fde("squad", "approve", "--answer", "yes")
        self.fde("squad", "continue")
        self.assertIn("Published:", self.fde("squad", "approve"))
        self.assertTrue((self.registros / "documentos/incident.md").exists())

    def test_marcadores(self):
        self.importar_motor()
        textos, contagem = self.sensiveis.mascarar([f"{CPF} {CARTAO} {AWS} e [KEY-4] e [CHAVE-7]"])
        self.assertEqual(textos, ["[CPF-1] [CARD-1] [KEY-8] e [KEY-4] e [CHAVE-7]"])
        self.assertIn("chave da AWS", contagem)  # o tipo interno não muda: ele está gravado em execuções
        self.assertEqual(self.sensiveis.descrever("a", self.sensiveis.achar(AWS)), ["a, line 1: AWS key"])

    def test_trava(self):
        self.assertEqual(self.guarda("Bash", command="git push"), "ask")
        for ruim in ("{quebrado", "", "[]", "null", "3", '{"motor": null}', '{"motor": []}', '{"motor": {"altera o GitHub": 3}}'):
            (self.base / "motor/en.json").write_text(ruim)
            for c in ("git push", "gh pr create", ".fdetools/fde squad approve"):
                self.assertEqual(self.guarda("Bash", command=c), "ask", ruim)
        self.assertIsNone(self.guarda("Bash", command="ls"))

    def test_manifesto_ausente_ou_ilegivel_vale_portugues(self):
        for conteudo in (None, "{", "[]", '{"idioma": 3}'):
            m = self.base / "manifesto.json"
            m.unlink(missing_ok=True) if conteudo is None else m.write_text(conteudo)
            self.assertIn("ações abertas", self.fde("summary"))
            self.assertEqual(self.guarda("Bash", command="git push"), "ask")


class TestConstrucaoEmIngles(ComWorkspace):
    IDIOMA = "en"

    def test_pedido_ao_programador(self):
        self.importar_motor()
        t = lambda titulo, s: {"titulo": titulo, "situacao": s}
        b = t("B", "pendente")
        self.assertEqual(self.construcao._lista([t("A", "pronta"), b, t("C", "pendente")], b), "1. A (done)\n2. B (this one)\n3. C")


class TestBoardNosDoisIdiomas(ComWorkspace):
    def pagina(self, idioma):
        (self.base / "manifesto.json").write_text(json.dumps({"idioma": idioma}))
        self.importar_motor()
        import importlib, sys
        sys.modules.pop("board", None)
        return importlib.import_module("board").pagina().decode()

    def test_pagina(self):
        en, pt = self.pagina("en"), self.pagina("pt-BR")
        self.assertIn('<html lang="en">', en)
        self.assertIn('"trabalhando": "working"', en)
        self.assertIn('<html lang="pt-BR">', pt)
        self.assertNotIn("working", pt)
        for p in (en, pt):
            self.assertEqual(p.count("</script>"), 1)
            self.assertNotIn("/*TEXTOS*/", p)


if __name__ == "__main__":
    unittest.main()
