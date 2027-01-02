// O manifesto guarda o que foi instalado e o hash de cada arquivo, para que
// update e remover saibam o que a pessoa alterou.
import { createHash } from 'node:crypto';
import fs from 'node:fs';
import path from 'node:path';
import { ErroDeUso, ORIGEM } from './comum.js';
import { reconhecer, t } from './idioma.js';

const REL = '.fdetools/manifesto.json';
// O motor é comum; skills, agentes, squads, regras e modelos vêm em um dos idiomas.
const origens = (idioma) => [['pacote/fdetools', '.fdetools'],
  [`pacote/idiomas/${idioma}/fdetools`, '.fdetools'], [`pacote/idiomas/${idioma}/claude`, '.claude']];

export const hash = (conteudo) => createHash('sha256').update(conteudo).digest('hex');

export function hashDoArquivo(p) {
  return fs.existsSync(p) ? hash(fs.readFileSync(p)) : null;
}

/** Map de caminho no projeto -> conteúdo do pacote. */
export function arquivosDoPacote(idioma) {
  const mapa = new Map();
  for (const [de, para] of origens(idioma)) {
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
    ? '# Registros e execuções são privados: nunca os versione.\n/registros/\n/execucoes/\n/arvores/\n/copia-*\n__pycache__/\n*.novo\n'
    : '# Tudo aqui é privado e fica fora do git.\n*\n';
  gravarArquivo(destino, '.fdetools/.gitignore', texto);
}

export function lerManifesto(destino) {
  const p = path.join(destino, REL);
  if (!fs.existsSync(p)) return null;
  const m = JSON.parse(fs.readFileSync(p, 'utf8'));
  // Num projeto compartilhado o manifesto vem do repositório: nunca saia das nossas pastas.
  const nosso = (rel) => /^\.(fdetools|claude)\//.test(rel) && !rel.split('/').includes('..');
  m.arquivos = Object.fromEntries(Object.entries(m.arquivos ?? {}).filter(([rel]) => nosso(rel)));
  m.idioma = reconhecer(m.idioma) ?? 'pt-BR'; // até a 0.2.0 só havia português
  return m;
}

export function exigirManifesto(destino) {
  const m = lerManifesto(destino);
  if (!m) throw new ErroDeUso(t('O fdetools não está instalado aqui. Para instalar: npx fdetools init'));
  return m;
}

export function gravarManifesto(destino, dados) {
  gravarArquivo(destino, REL, JSON.stringify(dados, null, 2) + '\n');
}

/** Apaga as pastas vazias de `rel` para cima, sem passar da raiz do projeto. */
export function podar(destino, rel) {
  for (let d = path.dirname(rel); d !== '.'; d = path.dirname(d)) {
    const p = path.join(destino, d);
    if (!fs.existsSync(p)) continue;
    if (fs.readdirSync(p).length) return;
    fs.rmdirSync(p);
  }
}
