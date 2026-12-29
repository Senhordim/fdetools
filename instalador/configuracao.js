// Mescla os hooks e permissões do fdetools na configuração do Claude Code.
// Tudo o que é nosso menciona ".fdetools/"; é assim que sabemos o que retirar.
import fs from 'node:fs';
import path from 'node:path';
import { ErroDeUso } from './comum.js';

const MARCA = '.fdetools/';
const LIVRES = ['resumo', 'acao', 'decisao', 'squad lista', 'squad status', 'squad validar'];
const DA_PESSOA = ['squad aprovar', 'squad rejeitar']; // rodar e continuar seguem a regra normal: gastam dinheiro
const regra = (c) => `Bash(.fdetools/fde ${c}:*)`;

export const NOSSA = {
  permissions: { allow: LIVRES.map(regra), ask: DA_PESSOA.map(regra) },
  hooks: {
    PreToolUse: [{
      matcher: 'Bash|Write|Edit|NotebookEdit|mcp__.*',
      hooks: [{ type: 'command', command: 'python3 "$CLAUDE_PROJECT_DIR/.fdetools/motor/guarda.py"' }],
    }],
    SessionStart: [{
      hooks: [{ type: 'command', command: '"$CLAUDE_PROJECT_DIR/.fdetools/fde" sessao 2>&1 || true' }],
    }],
  },
};

const ehNosso = (item) => JSON.stringify(item).includes(MARCA);

export function mesclar(config, nossa = NOSSA) {
  const c = structuredClone(config);
  for (const secao of ['permissions', 'hooks']) {
    for (const [chave, itens] of Object.entries(nossa[secao] ?? {})) {
      c[secao] ??= {};
      const atuais = (c[secao][chave] ??= []);
      const vistos = new Set(atuais.map((i) => JSON.stringify(i)));
      atuais.push(...structuredClone(itens.filter((i) => !vistos.has(JSON.stringify(i)))));
    }
  }
  return c;
}

export function desmesclar(config) {
  const c = structuredClone(config);
  for (const secao of ['permissions', 'hooks']) {
    let mexeu = false;
    for (const [chave, itens] of Object.entries(c[secao] ?? {})) {
      if (!Array.isArray(itens) || !itens.some(ehNosso)) continue;
      mexeu = true;
      c[secao][chave] = itens.flatMap((i) => {
        if (!ehNosso(i)) return [i];
        // A pessoa pode ter posto um hook dela no mesmo grupo que o nosso.
        const dela = Array.isArray(i.hooks) ? i.hooks.filter((h) => !ehNosso(h)) : [];
        return dela.length ? [{ ...i, hooks: dela }] : [];
      });
      if (!c[secao][chave].length) delete c[secao][chave];
    }
    if (mexeu && !Object.keys(c[secao]).length) delete c[secao];
  }
  return c;
}

export const arquivoDe = (modo) => `.claude/settings${modo === 'compartilhado' ? '' : '.local'}.json`;

export function lerConfig(destino, modo) {
  const rel = arquivoDe(modo);
  const p = path.join(destino, rel);
  if (!fs.existsSync(p)) return null;
  let c;
  try { c = JSON.parse(fs.readFileSync(p, 'utf8')); } catch { /* cai na recusa abaixo */ }
  const objeto = (v) => v && typeof v === 'object' && !Array.isArray(v);
  const listas = (v) => v === undefined || (objeto(v) && ['allow', 'ask', 'deny', 'PreToolUse', 'SessionStart']
    .every((k) => v[k] === undefined || Array.isArray(v[k])));
  if (!objeto(c) || !listas(c.permissions) || !listas(c.hooks)) {
    throw new ErroDeUso(`${rel} é inválido. Corrija o arquivo e rode de novo; nada foi alterado.`);
  }
  return c;
}

export function gravarConfig(destino, modo, config) {
  const p = path.join(destino, arquivoDe(modo));
  if (!Object.keys(config).length) return fs.rmSync(p, { force: true });
  fs.mkdirSync(path.dirname(p), { recursive: true });
  fs.writeFileSync(p, JSON.stringify(config, null, 2) + '\n');
}
