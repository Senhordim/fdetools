// O manifesto guarda o que foi instalado e o hash de cada arquivo, para que
// update e remover saibam o que a pessoa alterou.
import { createHash } from 'node:crypto';
import fs from 'node:fs';
import path from 'node:path';
import { ORIGEM } from './comum.js';

const REL = '.fdetools/manifesto.json';
const ORIGENS = [['pacote/fdetools', '.fdetools'], ['pacote/claude', '.claude']];

export const hash = (conteudo) => createHash('sha256').update(conteudo).digest('hex');

export function hashDoArquivo(p) {
  return fs.existsSync(p) ? hash(fs.readFileSync(p)) : null;
}

/** Map de caminho no projeto -> conteúdo do pacote. */
export function arquivosDoPacote() {
  const mapa = new Map();
  for (const [de, para] of ORIGENS) {
    const raiz = path.join(ORIGEM, de);
    for (const e of fs.readdirSync(raiz, { recursive: true, withFileTypes: true })) {
      if (!e.isFile()) continue;
      const p = path.join(e.parentPath ?? e.path, e.name);
      const rel = path.relative(raiz, p);
      if (rel.includes('__pycache__') || e.name === '.DS_Store') continue;
      mapa.set(path.posix.join(para, ...rel.split(path.sep)), fs.readFileSync(p));
    }
  }
  return mapa;
}

export function gravarArquivo(destino, rel, conteudo) {
  const p = path.join(destino, rel);
  fs.mkdirSync(path.dirname(p), { recursive: true });
  fs.writeFileSync(p, conteudo);
  if (rel === '.fdetools/fde') fs.chmodSync(p, 0o755);
}

export function gravarIgnorados(destino, modo) {
  const texto = modo === 'compartilhado'
    ? '# Registros e execuções são privados: nunca os versione.\n/registros/\n/execucoes/\n/copia-*\n__pycache__/\n*.novo\n'
    : '# Tudo aqui é privado e fica fora do git.\n*\n';
  gravarArquivo(destino, '.fdetools/.gitignore', texto);
}

export function lerManifesto(destino) {
  const p = path.join(destino, REL);
  return fs.existsSync(p) ? JSON.parse(fs.readFileSync(p, 'utf8')) : null;
}

export function gravarManifesto(destino, dados) {
  gravarArquivo(destino, REL, JSON.stringify(dados, null, 2) + '\n');
}
