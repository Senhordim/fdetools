import subprocess, sys, unittest
from apoio import ComWorkspace


class TestIsolamento(ComWorkspace):
    def setUp(self):
        super().setUp()
        self.fde("novo", "acme"); self.fde("novo", "beta")

    def test_cliente_ativo_e_liberado(self):
        self.assertIsNone(self.guarda("Read", file_path=str(self.raiz / "clientes/acme/projeto.md")))
        self.assertIsNone(self.guarda("Bash", command="cat clientes/acme/projeto.md"))

    def test_outro_cliente_e_bloqueado_em_toda_ferramenta_de_arquivo(self):
        alvo = str(self.raiz / "clientes/beta/projeto.md")
        for f in ("Read", "Write", "Edit"):
            self.assertEqual(self.guarda(f, file_path=alvo), "deny", f)
        self.assertEqual(self.guarda("Grep", pattern="x", path="clientes/beta"), "deny")
        self.assertEqual(self.guarda("Glob", pattern="clientes/beta/**"), "deny")

    def test_caminho_relativo_com_dois_pontos_e_bloqueado(self):
        self.assertEqual(self.guarda("Read", cwd=self.raiz / "clientes/acme",
                                     file_path="../beta/projeto.md"), "deny")

    def test_link_simbolico_nao_contorna(self):
        (self.raiz / "atalho").symlink_to(self.raiz / "clientes/beta")
        self.assertEqual(self.guarda("Read", file_path=str(self.raiz / "atalho/projeto.md")), "deny")

    def test_busca_em_todos_os_clientes_e_bloqueada(self):
        self.assertEqual(self.guarda("Grep", pattern="x", path="clientes"), "deny")
        self.assertEqual(self.guarda("Bash", command="grep -r x clientes/*/projeto.md"), "deny")
        self.assertEqual(self.guarda("Bash", command='cat "clientes/beta/projeto.md"'), "deny")

    def test_pasta_clientes_de_outro_repositorio_e_liberada(self):
        self.assertIsNone(self.guarda("Bash", cwd="/tmp", command="cat src/clientes/beta/Lista.tsx"))
        self.assertIsNone(self.guarda("Read", file_path="/tmp/repo/clientes/beta/a.ts"))

    def test_variavel_de_ambiente_define_o_cliente(self):
        self.env["FDE_CLIENTE"] = "beta"
        self.assertEqual(self.guarda("Read", file_path=str(self.raiz / "clientes/acme/projeto.md")), "deny")

    def test_trocar_de_cliente_pede_confirmacao(self):
        self.assertEqual(self.guarda("Bash", command="./fde usar beta"), "ask")


class TestAcoesDeRisco(ComWorkspace):
    def test_comandos_com_efeito_externo_pedem_confirmacao(self):
        for c in ("git push origin main", "cd app && git -C . push", "gh pr merge 3",
                  "kubectl --context prod delete pod x", "helm upgrade api ./c",
                  "terraform apply -auto-approve", "fly deploy", "npm publish",
                  "docker push x/y", "aws s3 rm s3://b --recursive",
                  "aws ec2 terminate-instances --instance-ids i-1",
                  "psql $URL -c 'DELETE FROM users'", "psql -c \"update users set a=1\"",
                  "curl -X POST https://api.cliente.com/x", "curl -d a=1 https://api.cliente.com",
                  "ssh prod uptime", "rm -rf build"):
            self.assertEqual(self.guarda("Bash", command=c), "ask", c)

    def test_comandos_de_leitura_passam(self):
        for c in ("git status", "git log --oneline", "kubectl get pods", "terraform plan",
                  "aws s3 ls", "aws ec2 describe-instances", "psql -c 'select * from users'",
                  "curl https://api.cliente.com/health", "curl -X POST http://localhost:3000/x",
                  "fly logs", "gh pr view 3", "ls -la", "./fde resumo"):
            self.assertIsNone(self.guarda("Bash", command=c), c)

    def test_mcp_que_escreve_pede_confirmacao(self):
        for f in ("mcp__slack__send_message", "mcp__claude_ai_Atlassian__createJiraIssue",
                  "mcp__claude_ai_Atlassian__transitionJiraIssue", "mcp__fly-mcp__restart_machine"):
            self.assertEqual(self.guarda(f), "ask", f)

    def test_mcp_que_le_passa(self):
        for f in ("mcp__claude_ai_Atlassian__getJiraIssue", "mcp__x__list_comments",
                  "mcp__db__mei_db_query", "mcp__claude_ai_Meetings__get_meeting_transcript"):
            self.assertIsNone(self.guarda(f), f)

    def test_entrada_ilegivel_bloqueia(self):
        r = subprocess.run([sys.executable, str(self.raiz / "tools/guarda.py")],
                           input="não é json", capture_output=True, text=True)
        self.assertEqual(r.returncode, 2)


if __name__ == "__main__":
    unittest.main()
