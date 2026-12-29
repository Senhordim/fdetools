import { spawnSync } from 'node:child_process';
import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';

export class ErroDeUso extends Error {}

export const ORIGEM = path.dirname(path.dirname(fileURLToPath(import.meta.url)));
export const VERSAO = JSON.parse(fs.readFileSync(path.join(ORIGEM, 'package.json'), 'utf8')).version;

/** Saída do comando, ou null se ele falhou ou não existe. */
export function saida(cmd, args, cwd) {
  const r = spawnSync(cmd, args, { cwd, encoding: 'utf8' });
  return r.status === 0 ? r.stdout.trim() : null;
}

const INICIO = '# >>> fdetools';
const FIM = '# <<< fdetools';
const BLOCO = [INICIO, '/.fdetools/', '/.claude/skills/fde-*/', '/.claude/agents/fde-*.md',
  '/.claude/settings.local.json', FIM, ''].join('\n');

function arquivoDeExclusao(destino) {
  const rel = saida('git', ['rev-parse', '--git-path', 'info/exclude'], destino);
  return rel && path.resolve(destino, rel);
}

function semBloco(texto) {
  const a = texto.indexOf(INICIO);
  const b = texto.indexOf(FIM, a);
  return a < 0 || b < 0 ? texto : texto.slice(0, a) + texto.slice(b + FIM.length).replace(/^\n/, '');
}

/** Esconde a instalação do git sem tocar no .gitignore do projeto. */
export function excluirDoGit(destino, excluir) {
  const p = arquivoDeExclusao(destino);
  if (!p) return;
  const atual = fs.existsSync(p) ? fs.readFileSync(p, 'utf8') : '';
  const limpo = semBloco(atual);
  const novo = excluir ? limpo + (limpo && !limpo.endsWith('\n') ? '\n' : '') + BLOCO : limpo;
  if (novo === atual) return;
  fs.mkdirSync(path.dirname(p), { recursive: true });
  fs.writeFileSync(p, novo);
}
