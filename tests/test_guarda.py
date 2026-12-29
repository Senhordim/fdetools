import subprocess, sys, unittest
from apoio import ComWorkspace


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
                  "fly logs", "gh pr view 3", "ls -la", ".fdetools/fde resumo"):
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
        r = subprocess.run([sys.executable, str(self.raiz / ".fdetools/motor/guarda.py")],
                           input="não é json", capture_output=True, text=True)
        self.assertEqual(r.returncode, 2)


class TestExecucoes(ComWorkspace):
    ESTADO = ".fdetools/execucoes/e/estado.json"

    def test_decidir_pela_pessoa_pede_confirmacao(self):
        for c in (".fdetools/fde squad aprovar", ".fdetools/fde squad rejeitar --motivo x",
                  "cd /x && '/a b/.fdetools/fde' squad aprovar", "python3 .fdetools/motor/fde.py squad  aprovar e"):
            self.assertEqual(self.guarda("Bash", command=c), "ask", c)
        for c in (".fdetools/fde squad status", ".fdetools/fde squad rodar t 'pedido'"):
            self.assertIsNone(self.guarda("Bash", command=c), c)

    def test_agente_do_motor_nao_comanda_squads(self):
        self.env["FDE_AGENTE"] = "1"
        for c in ("aprovar", "rodar t p", "status"):
            self.assertEqual(self.guarda("Bash", command=f".fdetools/fde squad {c}"), "deny", c)

    def test_conversa_nao_escreve_em_execucoes(self):
        for alvo in (self.ESTADO, ".fdetools/execucoes/e/definicao.json", ".fdetools/execucoes/e/escopo/v1.md"):
            for f in ("Write", "Edit"):
                self.assertEqual(self.guarda(f, file_path=str(self.raiz / alvo)), "deny", alvo)
        self.assertEqual(self.guarda("Edit", file_path="../execucoes/e/estado.json", cwd=self.base / "motor"), "deny")
        self.assertIsNone(self.guarda("Read", file_path=str(self.raiz / self.ESTADO)))
        self.assertIsNone(self.guarda("Write", file_path=str(self.registros / "projeto.md")))
        self.assertIsNone(self.guarda("Write", file_path=str(self.raiz / "src/execucoes/a.py")))

    def test_bash_so_le_execucoes(self):
        e = self.ESTADO
        for c in (f"cat {e}", f"cat {e} | grep x | head -3", f"ls .fdetools/execucoes 2>/dev/null",
                  f"diff {e} {e}", f".fdetools/fde squad rodar t p --anexo {e}", "rm src/execucoes/a.py"):
            self.assertIsNone(self.guarda("Bash", command=c), c)
        for c in (f"echo x > {e}", f"sed -i s/a/b/ {e}", f"rm {e}", f"python3 -c 'open(\"{e}\",\"w\")'",
                  f"cat a >> {e}", f"cat {e} && mv a {e}", f"cat $(rm {e})", f"cat x | tee {e}"):
            self.assertEqual(self.guarda("Bash", command=c), "deny", c)

    def test_caminho_relativo_para_execucoes(self):
        for c in ("cd .fdetools && sed -i s/a/b/ execucoes/e/estado.json", f"cd '{self.base}' && rm execucoes/e/estado.json"):
            self.assertEqual(self.guarda("Bash", command=c), "deny", c)
        for c in ("echo x > execucoes/e/estado.json", "python3 -c \"open('execucoes/e/estado.json','w')\"", "cd execucoes/e && rm estado.json"):
            self.assertEqual(self.guarda("Bash", command=c, cwd=self.base), "deny", c)
        for c in ("cat execucoes/e/estado.json", "echo x > registros/a.md", "cat execucoes/e/a.md; echo ---; ls execucoes"):
            self.assertIsNone(self.guarda("Bash", command=c, cwd=self.base), c)

    def test_bash_de_dentro_da_pasta_de_execucoes(self):
        dentro = self.base / "execucoes/e"; dentro.mkdir(parents=True)
        self.assertEqual(self.guarda("Bash", command="echo x > estado.json", cwd=dentro), "deny")
        self.assertIsNone(self.guarda("Bash", command="cat estado.json", cwd=dentro))


if __name__ == "__main__":
    unittest.main()
