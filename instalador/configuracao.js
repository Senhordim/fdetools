// Mescla os hooks e permissões do fdetools na configuração do Claude Code.
// O manifesto guarda o que foi posto; é assim que sabemos o que retirar.
import fs from 'node:fs';
import path from 'node:path';
import { ErroDeUso } from './comum.js';
import { t } from './idioma.js';

const LIVRES = ['summary', 'action', 'decision', 'board', 'squad list', 'squad status', 'squad validate'];
const DA_PESSOA = ['squad approve', 'squad reject', 'squad aprovar', 'squad rejeitar']; // run e continue seguem a regra normal: gastam dinheiro
const regra = (c) => `Bash(.fdetools/fde ${c}:*)`;

export const NOSSA = {
  permissions: { allow: LIVRES.map(regra), ask: DA_PESSOA.map(regra) },
  hooks: {
    PreToolUse: [{
      matcher: 'Bash|Write|Edit|NotebookEdit|mcp__.*',
      hooks: [{ type: 'command', command: 'python3 "$CLAUDE_PROJECT_DIR/.fdetools/motor/guarda.py"' }],
    }],
    SessionStart: [{
      hooks: [{ type: 'command', command: '"$CLAUDE_PROJECT_DIR/.fdetools/fde" session 2>&1 || true' }],
    }],
  },
};

/** O hook até a versão 0.2.0. Sai mesmo se não estiver no manifesto: com o novo, as regras seriam lidas duas vezes. */
export const ANTIGOS = {
  hooks: { SessionStart: [{ hooks: [{ type: 'command', command: '"$CLAUDE_PROJECT_DIR/.fdetools/fde" sessao 2>&1 || true' }] }] },
};

/** Acrescenta o que é nosso. `postos` é o que faltava, para depois retirar só isso. */
export function mesclar(config, nossa = NOSSA) {
  const c = structuredClone(config);
  const postos = {};
  for (const [secao, listas] of Object.entries(nossa)) {
    for (const [chave, itens] of Object.entries(listas)) {
      const atuais = ((c[secao] ??= {})[chave] ??= []);
      const vistos = new Set(atuais.map((i) => JSON.stringify(i)));
      const novos = itens.filter((i) => !vistos.has(JSON.stringify(i)));
      atuais.push(...structuredClone(novos));
      if (novos.length) (postos[secao] ??= {})[chave] = structuredClone(novos);
    }
  }
  return { config: c, postos };
}

/** Retira só o que o fdetools pôs; regras da pessoa ficam, mesmo que citem o fdetools. */
export function desmesclar(config, postos = NOSSA) {
  const c = structuredClone(config);
  for (const [secao, listas] of Object.entries(postos)) {
    for (const [chave, itens] of Object.entries(listas)) {
      if (!Array.isArray(c[secao]?.[chave])) continue;
      c[secao][chave] = secao === 'hooks'
        ? semHooks(c.hooks[chave], new Set(itens.flatMap((g) => g.hooks.map((h) => h.command))))
        : c[secao][chave].filter((i) => !itens.includes(i));
      if (!c[secao][chave].length) delete c[secao][chave];
    }
    if (c[secao] && !Object.keys(c[secao]).length) delete c[secao];
  }
  return c;
}

/** A pessoa pode ter posto um hook dela no mesmo grupo que o nosso. */
function semHooks(grupos, comandos) {
  return grupos.flatMap((g) => {
    const dela = g.hooks?.filter((h) => !comandos.has(h.command));
    if (!dela || dela.length === g.hooks.length) return [g];
    return dela.length ? [{ ...g, hooks: dela }] : [];
  });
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
    throw new ErroDeUso(t('{rel} é inválido. Corrija o arquivo e rode de novo; nada foi alterado.', { rel }));
  }
  return c;
}

export function gravarConfig(destino, modo, config) {
  const p = path.join(destino, arquivoDe(modo));
  if (!Object.keys(config).length) return fs.rmSync(p, { force: true });
  fs.mkdirSync(path.dirname(p), { recursive: true });
  fs.writeFileSync(p, JSON.stringify(config, null, 2) + '\n');
}
