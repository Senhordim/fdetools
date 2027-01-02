"""O board: uma página local que mostra os agentes trabalhando. Só lê; nunca escreve em uma execução."""
import fcntl
import json
import os
import socket
import threading
import time
import webbrowser
from datetime import datetime
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from socketserver import TCPServer
from urllib.parse import parse_qs, urlsplit

from definicao import passo as passo_da_definicao
from execucao import TERMINADAS, Execucao
from nucleo import CATALOGO, FDE, IDIOMA, Erro, tr

PORTA = 4321
COMECO = 5  # segundos entre criar a execução e o motor anotar o próprio processo
PAUSAS = {"checkpoint": "decisao", "revisao": "decisao", "falha": "falha", "custo": "custo"}
POLITICA = ("default-src 'none'; style-src 'unsafe-inline'; script-src 'unsafe-inline'; connect-src 'self'; "
            "base-uri 'none'; form-action 'none'; frame-ancestors 'none'")


# --- o que a página mostra ---

def retrato(id_=None):
    """A lista de execuções, da mais nova para a mais velha, e os detalhes de uma delas."""
    vistas = []
    for e in reversed(Execucao.todas()):
        try:
            vistas.append(_detalhes(_atualizada(e)))
        except (Erro, KeyError, TypeError, ValueError, AttributeError, OSError, StopIteration):
            pass  # incompleta ou apagada no meio da leitura: as outras continuam
    vistas.sort(key=lambda v: v["criada"], reverse=True)
    atual = (next((v for v in vistas if v["id"] == id_), None)
             or next((v for v in vistas if v["situacao"] == "rodando"), None)
             or next(iter(vistas), None))
    return {"execucoes": [{c: v[c] for c in ("id", "squad", "situacao")} for v in vistas], "atual": atual}


def _atualizada(e):
    """Lê de novo se o motor parece morto: ele pode ter gravado o fim e saído durante a leitura."""
    return Execucao.abrir(e.pasta) if _situacao(e) in ("interrompida", "parada") else e


def _detalhes(e):
    situacao = _situacao(e)
    pausa = e.estado["pausa"] or {}
    colunas = {}
    for _ in e.definicao["passos"]:  # a ordem do arquivo é livre: repete até as colunas se acomodarem
        for p in e.definicao["passos"]:
            colunas[p["id"]] = 1 + max((colunas.get(d, 0) for d in p["depende"]), default=-1)
    return {
        "id": e.estado["id"], "squad": e.estado["squad"], "entrada": e.estado["entrada"], "situacao": situacao,
        "criada": datetime.fromisoformat(e.estado["criada"]).timestamp(), "custo": round(e.custo(), 6), "limite": e.estado["limite_usd"],
        "aviso": pausa.get("mensagem"), "comandos": _comandos(e, situacao),
        "passos": [_passo(e, p, colunas[p["id"]], situacao) for p in e.definicao["passos"]],
    }


def _situacao(e):
    gravada, pausa = e.estado["situacao"], e.estado["pausa"]
    if gravada in TERMINADAS:
        return gravada
    if pausa:
        return PAUSAS[pausa["tipo"]]
    if _motor_vivo(e):
        return "rodando"
    return "interrompida" if gravada == "rodando" else "parada"


def _motor_vivo(e):
    """O processo anotado existe e a trava está em uso: só o número poderia ser de outro programa.

    A trava só é testada se o processo existe, para não atrapalhar um motor que está começando.
    """
    try:
        pid = int((e.pasta / "trava.pid").read_text(encoding="utf-8"))
    except (FileNotFoundError, ValueError):
        return time.time() - (e.pasta / "estado.json").stat().st_mtime < COMECO
    try:
        os.kill(pid, 0)
    except ProcessLookupError:
        return False
    except PermissionError:
        pass
    with open(e.pasta / "trava.pid", encoding="utf-8") as f:
        try:
            fcntl.flock(f, fcntl.LOCK_SH | fcntl.LOCK_NB)
        except OSError:
            return True
    return False


def _comandos(e, situacao):
    id_, pausa = e.estado["id"], e.estado["pausa"]
    if situacao == "decisao":
        aceita = passo_da_definicao(e.definicao, pausa["passo"]).get("aceita_resposta")
        return [f"{FDE} approve {id_}" + (' --answer "..."' if aceita else ""), f'{FDE} reject {id_} --reason "..."']
    if situacao == "custo":
        return [f"{FDE} continue {id_} --limit N"]
    return [f"{FDE} continue {id_}"] if situacao in ("falha", "interrompida", "parada") else []


def _passo(e, p, coluna, situacao):
    s, pausa = e.passo(p["id"]), e.estado["pausa"]
    agora = s["situacao"]
    if pausa and pausa["passo"] == p["id"]:
        agora = "esperando"
    elif agora == "rodando" and situacao != "rodando":
        agora = "interrompido"
    progresso = e.progresso(p["id"]) or {}
    fase = progresso.get("fase") if agora == "rodando" else None  # depois de uma parada, a fase gravada é antiga
    documento = e.caminho_saida(p["id"])
    return {
        "id": p["id"], "coluna": coluna, "depende": p["depende"], "agente": p.get("agente"), "revisor": p.get("revisor"),
        "revisa": p.get("revisa"), "checkpoint": p.get("checkpoint"), "situacao": agora,
        "inicio": _instante(s["inicio"]), "fim": _instante(s["fim"]), "custo": e.custo_do_passo(p["id"]),
        "resumo": s["resumo"], "pendencias": s["pendencias"], "voltas": s["voltas"], "critica": s["critica"],
        "documento": str(documento) if documento else None,
        "anterior": s["situacao"] != "concluido" and not (agora == "esperando" and pausa["tipo"] == "revisao"),
        "fase": {**fase, "inicio": _instante(fase["inicio"])} if fase else None,
        "tarefas": [_tarefa(t, bool(fase) and fase["tarefa"] == n) for n, t in enumerate(progresso.get("tarefas", []), 1)],
    }


def _tarefa(t, em_curso):
    return {"titulo": t["titulo"], "voltas": t["voltas"], "resumo": t["resumo"],
            "situacao": "rodando" if em_curso else t["situacao"]}


def _instante(carimbo):
    return datetime.fromisoformat(carimbo).timestamp() if carimbo else None


# --- o servidor ---

class _Servidor(ThreadingHTTPServer):
    def server_bind(self):
        TCPServer.server_bind(self)  # o do HTTPServer consulta o DNS, o que pode demorar
        self.server_name, self.server_port = self.server_address[:2]


class _Pedido(BaseHTTPRequestHandler):
    pagina = b""
    timeout = 10

    def do_GET(self):
        # Sem isto, um site poderia apontar o próprio domínio para 127.0.0.1 e ler os dados do cliente.
        if self.headers.get("Host") not in {f"{h}:{self.server.server_port}" for h in ("127.0.0.1", "localhost")}:
            return self._responder(403, "text/plain", b"")
        url = urlsplit(self.path)
        if url.path == "/":
            return self._responder(200, "text/html", self.pagina)
        if url.path == "/api/estado":
            dados = retrato(parse_qs(url.query).get("id", [None])[0])
            return self._responder(200, "application/json", json.dumps(dados, ensure_ascii=False).encode("utf-8"))
        self._responder(404, "text/plain", b"")

    def _responder(self, codigo, tipo, corpo):
        self.send_response(codigo)
        for nome, valor in (("Content-Type", f"{tipo}; charset=utf-8"), ("Content-Length", str(len(corpo))),
                            ("Cache-Control", "no-store"), ("X-Content-Type-Options", "nosniff"),
                            ("Content-Security-Policy", POLITICA)):
            self.send_header(nome, valor)
        try:
            self.end_headers()
            self.wfile.write(corpo)
        except ConnectionError:
            pass  # a aba foi fechada

    def log_message(self, *_):
        pass


def pagina():
    """O board.html com o idioma do projeto e as traduções."""
    textos = json.dumps(CATALOGO.get("board", {}), ensure_ascii=False).replace("</", "<\\/")
    html = Path(__file__).with_name("board.html").read_text(encoding="utf-8")
    return html.replace('lang="pt-BR"', f'lang="{IDIOMA}"', 1).replace("/*TEXTOS*/{}", textos, 1).encode("utf-8")


def servir(porta=None, abrir=True):
    _Pedido.pagina = pagina()
    with _abrir_servidor(porta) as servidor:
        endereco = f"http://127.0.0.1:{servidor.server_port}"
        try:
            print(tr("Board em {endereco}\nPara encerrar: Ctrl+C. As squads não param.", endereco=endereco), flush=True)
            if abrir:
                # à parte: um navegador de terminal só devolve o controle ao fechar
                threading.Thread(target=webbrowser.open, args=(endereco,), daemon=True).start()
            servidor.serve_forever()
        except KeyboardInterrupt:
            print(tr("\nBoard encerrado. Se há uma squad rodando, ela continua."))


def _abrir_servidor(porta):
    if porta is not None:
        if not porta.isdigit() or not 1 <= int(porta) <= 65535:
            raise Erro(tr("A porta precisa ser um número de 1 a 65535, e não '{porta}'.", porta=porta))
        portas = [int(porta)]
    else:
        portas = range(PORTA, PORTA + 50)
    for p in portas:
        if _ocupada(p):
            continue
        try:
            return _Servidor(("127.0.0.1", p), _Pedido)
        except PermissionError:
            raise Erro(tr("O sistema não deixa usar a porta {p}. Escolha outra com --port.", p=p)) from None
        except OSError:
            continue
    raise Erro(tr("A porta {x} está ocupada. Escolha outra com --port.", x=portas[0]) if porta
               else tr("As portas de {x} a {x2} estão ocupadas. Escolha outra com --port.", x=portas[0], x2=portas[-1]))


def _ocupada(porta):
    """O macOS deixaria escutar em 127.0.0.1 por cima de um servidor que escuta em todos os endereços."""
    for endereco in ("127.0.0.1", "::1"):
        try:
            socket.create_connection((endereco, porta), timeout=0.5).close()
            return True
        except OSError:
            pass
    return False
