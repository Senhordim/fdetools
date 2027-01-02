"""Dados fictícios. As chaves são montadas por partes para não parecerem vazamento a quem varre o repositório."""
CORPO = "aB3dE5fG7hJ9kL1mN3pQ5rS7tU9vW1xY3zA5bC7d"
AWS = "AKIA" + "ZQ3DRSTUVWXY2345"
CHAVES = {
    "chave da AWS": [AWS, "ASIA" + "ZQ3DRSTUVWXY2345"],
    "chave do GitHub": ["ghp_" + CORPO[:36], "github_pat_" + CORPO + "_" + CORPO],
    "chave da Anthropic": ["sk-ant-" + "api03-" + CORPO],
    "chave da OpenAI": ["sk-" + "proj-" + CORPO, "sk-" + CORPO],
    "chave do Google": ["AIza" + CORPO[:35]],
    "chave do Slack": ["xoxb-" + "123456789012-" + CORPO[:24], "https://hooks.slack.com/services/" + "T0AB12CD3/B0AB12CD3/" + CORPO[:24]],
}
PRIVADA = "-----BEGIN RSA " + "PRIVATE KEY-----\n" + "\n".join([CORPO + CORPO[:24]] * 3) + "\n-----END RSA " + "PRIVATE KEY-----"
CPF, CPF2, CARTAO = "529.982.247-25", "111.444.777-35", "4539 1488 0343 6467"
