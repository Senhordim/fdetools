#!/usr/bin/env python3
"""Dublê do `claude`: responde pelo roteiro em $FDE_FALSO/roteiro.json e registra cada chamada."""
import json, os, sys, time
from pathlib import Path

base, passo = Path(os.environ["FDE_FALSO"]), os.environ.get("FDE_PASSO", "?")
chamadas = base / "chamadas"; chamadas.mkdir(exist_ok=True)
pedido = sys.stdin.read()
n = 1
while True:
    try:
        with open(chamadas / f"{passo}-{n}.json", "x") as f:
            json.dump({"args": sys.argv[1:], "pedido": pedido, "cwd": os.getcwd(), "pid": os.getpid(),
                       "env": {k: v for k, v in os.environ.items() if k.startswith("FDE_") or "FICTICI" in k}}, f)
        break
    except FileExistsError:
        n += 1

respostas = json.loads((base / "roteiro.json").read_text()).get(passo, [])
r = respostas[min(n, len(respostas)) - 1] if respostas else {}
marca = base / f"rodando-{passo}"; marca.write_text("")
(base / f"pico-{passo}-{n}").write_text(str(len(list(base.glob("rodando-*")))))
if "esperar_por" in r:
    limite = time.time() + 5
    while not (chamadas / f"{r['esperar_por']}-1.json").exists():
        if time.time() > limite:
            sys.exit(3)
        time.sleep(0.01)
time.sleep(r.get("dormir", 0))
for caminho, texto in r.get("arquivos", {}).items():
    Path(caminho).parent.mkdir(parents=True, exist_ok=True); Path(caminho).write_text(texto)
for comando in r.get("comandos", []):
    os.system(comando)
(base / f"pico-{passo}-{n}b").write_text(str(len(list(base.glob("rodando-*")))))
marca.unlink()
if "bruto" in r:
    print(r["bruto"])
else:
    dados = {"documento": f"doc {passo} {n}", "resumo": f"resumo {passo}", "pendencias": []}
    if "veredito" in sys.argv[sys.argv.index("--json-schema") + 1]:
        dados.update(veredito="aprovado", motivos=[])
    dados.update(r.get("dados", {}))
    print(json.dumps({"type": "result", "is_error": r.get("is_error", False), "result": r.get("result", "ok"),
                      "structured_output": dados, "total_cost_usd": r.get("custo", 0.01), "session_id": f"s-{passo}-{n}"}))
sys.exit(r.get("codigo", 0))
