"""Uma execução de squad em disco. estado.json é a fonte da verdade."""
import fcntl
import hashlib
import json
import os
import shutil
import time
from contextlib import contextmanager
from datetime import date, datetime
from pathlib import Path

import sensiveis
from nucleo import BASE, EXECUCOES, REGISTROS, Erro, tr

TERMINADAS = ("concluida", "cancelada")
ESPERA_TRAVA = 0.5  # segundos: o board segura a trava por um instante ao conferir se o motor está vivo


def agora():
    return datetime.now()


def carimbo():
    return agora().isoformat(timespec="seconds")


def _livre(caminho):
    """O próprio caminho, ou o primeiro nome-2, nome-3... que não existe."""
    n, candidato = 2, caminho
    while candidato.exists():
        candidato = caminho.with_name(f"{caminho.stem}-{n}{caminho.suffix}")
        n += 1
    return candidato


def _hash(caminho):
    return hashlib.sha256(caminho.read_bytes()).hexdigest()


def _gravar_json(caminho, dados):
    temporario = caminho.with_suffix(".tmp")
    with open(temporario, "w", encoding="utf-8") as f:
        json.dump(dados, f, ensure_ascii=False, indent=2)
        f.flush()
        os.fsync(f.fileno())
    os.replace(temporario, caminho)


def _ler_json(caminho):
    return json.loads(caminho.read_text(encoding="utf-8"))


def passo_novo():
    return {"situacao": "pendente", "versao": 0, "voltas": 0, "custo_usd": 0, "inicio": None,
            "fim": None, "session_id": None, "resumo": "", "pendencias": [], "veredito": None,
            "critica": None, "hash": None, "ressalva": None, "editado": False, "orientacao": None}


class Execucao:
    def __init__(self, pasta, definicao, estado):
        self.pasta, self.definicao, self.estado = pasta, definicao, estado

    @property
    def arvore(self):
        """A cópia de trabalho de uma construção; só existe até a pessoa receber a branch."""
        return BASE / "arvores" / self.estado["id"]

    @property
    def nao_commitadas(self):
        return self.pasta / "nao-commitadas.md"

    @classmethod
    def criar(cls, slug_squad, definicao, entrada, limite_usd, anexos=()):
        EXECUCOES.mkdir(parents=True, exist_ok=True)
        base = f"{agora():%Y-%m-%d-%H%M}-{slug_squad}"
        pasta, n = EXECUCOES / base, 2
        while True:
            try:
                pasta.mkdir()  # falha se existir: dois comandos simultâneos não dividem a pasta
                break
            except FileExistsError:
                pasta, n = EXECUCOES / f"{base}-{n}", n + 1
        _gravar_json(pasta / "definicao.json", definicao)
        estado = {
            "id": pasta.name, "squad": slug_squad, "entrada": entrada, "limite_usd": limite_usd,
            "situacao": "rodando", "pausa": None, "criada": carimbo(),
            "passos": {p["id"]: passo_novo() for p in definicao["passos"]},
        }
        execucao = cls(pasta, _ler_json(pasta / "definicao.json"), estado)
        execucao.anexar(anexos)
        execucao.salvar()
        return execucao

    @classmethod
    def abrir(cls, pasta):
        try:
            return cls(pasta, _ler_json(pasta / "definicao.json"), _ler_json(pasta / "estado.json"))
        except FileNotFoundError:
            raise Erro(tr("Execução '{name}' não encontrada.", name=pasta.name)) from None
        except ValueError:  # JSON inválido ou bytes que não são texto
            raise Erro(tr("Os arquivos da execução '{name}' estão corrompidos.", name=pasta.name)) from None

    @staticmethod
    def todas():
        if not EXECUCOES.is_dir():
            return []
        achadas = []
        for p in sorted(EXECUCOES.glob("*/estado.json")):
            try:
                achadas.append(Execucao.abrir(p.parent))
            except (Erro, OSError):
                pass  # uma execução corrompida ou ilegível não pode travar as outras
        return achadas

    @staticmethod
    def pendentes():
        return [e for e in Execucao.todas() if e.estado["situacao"] not in TERMINADAS]

    def salvar(self):
        _gravar_json(self.pasta / "estado.json", self.estado)

    @contextmanager
    def trava(self):
        """Um processo por vez. O sistema libera a trava se o processo morrer."""
        with open(self.pasta / "trava.pid", "a+", encoding="utf-8") as f:
            limite = time.monotonic() + ESPERA_TRAVA
            while True:
                try:
                    fcntl.flock(f, fcntl.LOCK_EX | fcntl.LOCK_NB)
                    break
                except OSError:
                    if time.monotonic() > limite:
                        f.seek(0)
                        raise Erro(tr("Esta execução já está em andamento (processo {x}).", x=f.read().strip())) from None
                    time.sleep(0.02)
            f.truncate(0)
            f.write(str(os.getpid()))
            f.flush()
            self.estado = _ler_json(self.pasta / "estado.json")  # pode ter mudado desde o abrir
            for p in self.estado["passos"].values():
                if p["situacao"] == "rodando":  # quem rodava morreu: a trava é nossa
                    p["situacao"] = "pendente"
            yield

    def passo(self, passo_id):
        return self.estado["passos"][passo_id]

    def custo(self):
        return sum(self.custo_do_passo(i) for i in self.estado["passos"])

    def custo_do_passo(self, passo_id):
        """Um passo para_cada conta o próprio gasto em disco, para não perdê-lo se o motor morrer."""
        progresso = self.progresso(passo_id)
        return progresso["custo_usd"] if progresso else self.passo(passo_id)["custo_usd"]

    def progresso(self, passo_id):
        caminho = self.pasta / passo_id / "progresso.json"
        return _ler_json(caminho) if caminho.exists() else None

    def gravar_progresso(self, passo_id, dados):
        _gravar_json(self.pasta / passo_id / "progresso.json", dados)

    def caminho_saida(self, passo_id):
        versao = self.passo(passo_id)["versao"]
        return self.pasta / passo_id / f"v{versao}.md" if versao else None

    def gravar_saida(self, passo_id, texto):
        p = self.passo(passo_id)
        p["versao"] += 1
        caminho = self.caminho_saida(passo_id)
        caminho.parent.mkdir(exist_ok=True)
        caminho.write_text(texto.rstrip("\n") + "\n", encoding="utf-8")
        p.update(hash=_hash(caminho), editado=False)
        return caminho

    def gravar_dados(self, passo_id, dados):
        """Os dados estruturados que acompanham a versão atual do documento."""
        _gravar_json(self.caminho_saida(passo_id).with_suffix(".json"), dados)

    def ler_dados(self, passo_id):
        return _ler_json(self.caminho_saida(passo_id).with_suffix(".json"))

    def mudou_desde_revisao(self, passo_id):
        caminho = self.caminho_saida(passo_id)
        return bool(caminho) and (not caminho.exists() or _hash(caminho) != self.passo(passo_id)["hash"])

    def aceitar_edicao(self, passo_id):
        self.passo(passo_id)["hash"] = _hash(self.caminho_saida(passo_id))

    def anexos(self):
        pasta = self.pasta / "anexos"
        return sorted(pasta.iterdir()) if pasta.is_dir() else []

    def anexar(self, anexos):
        """Recebe pares (nome, bytes): o que se grava é exatamente o que foi conferido."""
        for nome, dados in anexos:
            destino = self.pasta / "anexos"
            destino.mkdir(exist_ok=True)
            _livre(destino / nome).write_bytes(dados)

    def publicar(self, passo_id, nome):
        origem = self.caminho_saida(passo_id)
        destino = REGISTROS / "documentos" / nome
        destino.parent.mkdir(parents=True, exist_ok=True)
        if destino.exists():
            if _hash(destino) == _hash(origem):
                return destino
            destino.rename(_livre(destino.with_name(f"{destino.stem}-{date.today()}{destino.suffix}")))
        shutil.copy(origem, destino)
        return destino


def ler_anexos(caminhos):
    for c in caminhos:
        if not Path(c).expanduser().is_file():
            raise Erro(tr("Anexo não encontrado ou não é um arquivo: {limpar}", limpar=sensiveis.limpar(c)))
    return [(Path(c).name, Path(c).expanduser().read_bytes()) for c in caminhos]
