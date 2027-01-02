import html, json, re, unittest

from apoio import REPO, ComWorkspace

READMES = {"en": REPO / "README.md", "pt-BR": REPO / "README.pt-BR.md"}
GUIAS = {"en": REPO / "docs/guia/guia.en.html", "pt-BR": REPO / "docs/guia/guia.pt-BR.html"}
TODOS = [*READMES.values(), *GUIAS.values()]


def texto(p):
    t = p.read_text()
    return html.unescape(re.sub(r"</?(?:code|span|b)[^>]*>", "`", t)) if p.suffix == ".html" else t


def ancora(titulo):
    return re.sub(r"[^\w\- ]", "", titulo.lower()).replace(" ", "-")


class TestDocs(ComWorkspace):
    def test_comandos_citados_existem(self):
        for p in TODOS:
            t = re.sub(r"### (?:Nomes até|Names up to).*?(?=\n### )", "", texto(p), flags=re.S)
            with self.subTest(p.name):
                subs = set(re.findall(r"fde squad ([a-z]+)", t))
                self.assertLessEqual(subs, {"list", "validate", "run", "status", "continue", "approve", "reject", "cancel"})
                self.assertLessEqual(set(re.findall(r"\.fdetools/fde ([a-z]+)", t)), {"summary", "action", "decision", "session", "board", "squad"})
                opcoes = set(re.findall(r"(?<![\w-])--([a-z][a-z-]+)", t)) - {"version"}
                self.assertLessEqual(opcoes, {"shared", "lang", "attach", "limit", "answer", "reason", "guidance", "step", "mask",
                                              "accept-sensitive", "port", "no-open", "owner", "due", "by", "source"})
                for skill in re.findall(r"`/(fde-[a-z-]+)`", t):
                    self.assertTrue((self.raiz / ".claude/skills" / skill / "SKILL.md").exists(), skill)

    def test_exemplo_de_squad_e_valido(self):
        for idioma, p in READMES.items():
            bloco = re.search(r"```json\n(.*?)```", p.read_text(), re.S).group(1)
            guia = re.search(r"<pre><code>(\{.*?)</code></pre>", GUIAS[idioma].read_text(), re.S).group(1)
            self.assertEqual(json.loads(bloco), json.loads(html.unescape(guia)), idioma)
            pasta = self.base / "squads" / f"exemplo-{idioma.lower()}"
            (pasta / "passos").mkdir(parents=True)
            for passo in json.loads(bloco)["passos"]:
                if "agente" in passo:
                    (pasta / "passos" / f"{passo['id']}.md").write_text("x")
                    self.assertIn(f"{passo['id']}.md", p.read_text())
            (pasta / "squad.json").write_text(bloco)
            self.fde("squad", "validate", pasta.name)

    def test_links_internos_e_arquivos(self):
        for p in READMES.values():
            t = p.read_text()
            sem_codigo = re.sub(r"```.*?```", "", t, flags=re.S)
            ancoras = {ancora(h) for h in re.findall(r"^#+ (.+)$", sem_codigo, re.M)}
            for alvo in re.findall(r"\]\(([^)]+)\)", t):
                with self.subTest(f"{p.name}: {alvo}"):
                    if alvo.startswith("#"):
                        self.assertIn(alvo[1:], ancoras)
                    elif not alvo.startswith("http"):
                        arquivo, _, secao = alvo.partition("#")
                        self.assertTrue((REPO / arquivo).exists())
                        if secao:
                            self.assertIn(secao, {ancora(h) for h in re.findall(r"^#+ (.+)$", (REPO / arquivo).read_text(), re.M)})
        for p in GUIAS.values():
            for img in re.findall(r'src="([^"]+)"', p.read_text()):
                self.assertTrue((p.parent / img).exists(), img)

    def test_mesma_estrutura_nos_dois_idiomas(self):
        marcas = lambda t: re.findall(r"^(#+) |^(```)\w*$", re.sub(r"```bash\n.*?```", "```\n```", t, flags=re.S), re.M)
        self.assertEqual(marcas(READMES["en"].read_text()), marcas(READMES["pt-BR"].read_text()))
        tags = lambda p: re.findall(r"<(section|h2|h3|table|tr|li|pre|figure|div)\b", p.read_text())
        self.assertEqual(tags(GUIAS["en"]), tags(GUIAS["pt-BR"]))


if __name__ == "__main__":
    unittest.main()
