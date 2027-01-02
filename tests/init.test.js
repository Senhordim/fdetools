import assert from 'node:assert/strict';
import { spawnSync } from 'node:child_process';
import fs from 'node:fs';
import path from 'node:path';
import test from 'node:test';
import { desmesclar, mesclar } from '../instalador/configuracao.js';
import { caminhoCom, escrever, existe, git, ler, lerJson, pasta, projeto, retrato, rodar } from './apoio.js';

const LOCAL = '.claude/settings.local.json';

test('projeto existente fica igual e o git não vê nada', (t) => {
  const d = projeto(t, { 'CLAUDE.md': 'regras da casa\n', '.gitignore': 'dist\n' });
  const r = rodar(d, ['init']);
  assert.equal(r.codigo, 0, r.texto);
  assert.equal(git(d, 'status', '--porcelain'), '');
  assert.equal(ler(d, 'CLAUDE.md'), 'regras da casa\n');
  assert.ok(existe(d, '.fdetools/registros/projeto.md'));
  assert.ok(existe(d, '.fdetools/registros/documentos'));
  assert.ok(existe(d, '.claude/skills/fde-day/SKILL.md'));
  assert.ok(existe(d, '.claude/agents/fde-revisor.md'));
  assert.match(r.texto, /\/fde-start/);
});

test('pasta vazia funciona e, com git init depois, os registros seguem ignorados', (t) => {
  const d = pasta(t);
  assert.equal(rodar(d, ['init']).codigo, 0);
  git(d, 'init', '-q');
  assert.match(git(d, 'check-ignore', '.fdetools/registros/projeto.md'), /projeto\.md/);
  assert.doesNotMatch(git(d, 'status', '--porcelain', '-uall'), /\.fdetools/);
});

test('configuração existente é preservada', (t) => {
  const minha = {
    model: 'opus', chaveNova: { a: 1 },
    permissions: { allow: ['Bash(ls:*)'], deny: ['Read(x)'] },
    hooks: { PreToolUse: [{ matcher: 'Bash', hooks: [{ type: 'command', command: 'meu.sh' }] }], Stop: [{ hooks: [] }] },
  };
  const d = pasta(t);
  escrever(d, LOCAL, minha);
  assert.equal(rodar(d, ['init']).codigo, 0);
  const c = lerJson(d, LOCAL);
  assert.equal(c.model, 'opus');
  assert.deepEqual(c.chaveNova, { a: 1 });
  assert.deepEqual(c.permissions.deny, ['Read(x)']);
  assert.equal(c.permissions.allow[0], 'Bash(ls:*)');
  assert.deepEqual(c.hooks.PreToolUse[0], minha.hooks.PreToolUse[0]);
  assert.equal(c.hooks.PreToolUse.length, 2);
  assert.deepEqual(c.hooks.Stop, minha.hooks.Stop);
  assert.deepEqual(lerJson(d, '.fdetools/copia-settings.local.json'), minha);
});

test('mesclar é idempotente e desmesclar devolve o original', () => {
  const nossa = { permissions: { allow: ['Bash(.fdetools/fde summary:*)'] }, hooks: { PreToolUse: [{ matcher: 'Bash', hooks: [{ type: 'command', command: 'x/.fdetools/motor/guarda.py' }] }] } };
  for (const minha of [{}, { a: 1 }, { permissions: { allow: ['Bash(ls)'] } }, { hooks: { PreToolUse: [{ matcher: 'Bash', hooks: [{ type: 'command', command: 'meu' }] }] } }]) {
    const { config, postos } = mesclar(minha, nossa);
    assert.deepEqual(mesclar(config, nossa), { config, postos: {} });
    assert.deepEqual(desmesclar(config, postos), minha);
  }
});

test('compartilhar versiona a squad, nunca os registros', (t) => {
  const d = projeto(t);
  assert.equal(rodar(d, ['init', '--shared']).codigo, 0);
  assert.ok(lerJson(d, '.claude/settings.json').hooks.PreToolUse);
  assert.ok(!existe(d, LOCAL));
  escrever(d, '.fdetools/execucoes/x/estado.json', '{}');
  const s = git(d, 'status', '--porcelain', '-uall');
  assert.match(s, /\.claude\/skills\/fde-day/);
  assert.match(s, /\.fdetools\/motor\/guarda\.py/);
  assert.doesNotMatch(s, /\.fdetools\/registros\/|execucoes\/|copia-/);
});

test('quem clona um projeto compartilhado recebe registros vazios no primeiro uso', (t) => {
  const d = projeto(t);
  rodar(d, ['init', '--shared']);
  fs.rmSync(path.join(d, '.fdetools/registros'), { recursive: true });
  const r = spawnSync(path.join(d, '.fdetools/fde'), ['resumo'], { encoding: 'utf8' });
  assert.equal(r.status, 0, r.stderr);
  assert.ok(existe(d, '.fdetools/registros/projeto.md'));
});

function recusa(d, padrao, args = ['init'], opcoes) {
  const antes = retrato(d);
  const r = rodar(d, args, opcoes);
  assert.equal(r.codigo, 1, r.texto);
  assert.match(r.texto, padrao);
  assert.doesNotMatch(r.texto, /\n\s+at /);
  assert.equal(retrato(d), antes);
}

test('não escreve nada quando recusa', async (t) => {
  await t.test('já instalado', (t) => {
    const d = pasta(t); rodar(d, ['init']);
    recusa(d, /npx fdetools update/);
  });
  await t.test('skill alheia com o mesmo nome', (t) => {
    const d = pasta(t); escrever(d, '.claude/skills/fde-day/SKILL.md', 'minha');
    recusa(d, /fde-day/);
  });
  await t.test('JSON inválido', (t) => {
    const d = pasta(t); escrever(d, LOCAL, '{ // oi');
    recusa(d, /settings\.local\.json.*inválido/);
  });
  await t.test('JSON que não é objeto', (t) => {
    const d = pasta(t); escrever(d, LOCAL, '[]');
    recusa(d, /inválido/);
  });
  await t.test('settings.local.json versionado', (t) => {
    recusa(projeto(t, { [LOCAL]: '{}' }), /--shared/);
  });
  await t.test('subpasta de repositório', (t) => {
    const d = projeto(t);
    const antes = retrato(d);
    const r = rodar(path.join(d, 'src'), ['init']);
    assert.equal(r.codigo, 1);
    assert.ok(r.texto.includes(d), r.texto);
    assert.equal(retrato(d), antes);
  });
  await t.test('pasta home', (t) => {
    const d = pasta(t);
    recusa(d, /home/, ['init'], { env: { ...process.env, HOME: d } });
  });
  await t.test('sem Python', (t) => {
    recusa(pasta(t), /Python 3\.9/, ['init'], { env: { HOME: '/x', PATH: caminhoCom(t, ['git']) } });
  });
  await t.test('Python antigo', (t) => {
    const PATH = caminhoCom(t, ['git'], { python3: '#!/bin/sh\necho "3 8"\n' });
    recusa(pasta(t), /Python 3\.9/, ['init'], { env: { HOME: '/x', PATH } });
  });
  await t.test('opção desconhecida', (t) => recusa(pasta(t), /--forcar/, ['init', '--forcar']));
});

test('git worktree', (t) => {
  const d = projeto(t);
  const w = path.join(pasta(t), 'arvore');
  git(d, 'worktree', 'add', '-q', w);
  const r = rodar(w, ['init']);
  assert.equal(r.codigo, 0, r.texto);
  assert.equal(git(w, 'status', '--porcelain'), '');
});

test('sem claude no PATH avisa e instala', (t) => {
  const d = pasta(t);
  const r = rodar(d, ['init'], { env: { HOME: '/x', PATH: caminhoCom(t, ['git', 'python3']) + ':/bin' } });
  assert.equal(r.codigo, 0, r.texto);
  assert.match(r.texto, /Claude Code não encontrado/);
});

test('o CLI instalado e os hooks rodam num caminho com espaço', (t) => {
  const d = projeto(t);
  rodar(d, ['init']);
  const { hooks } = lerJson(d, LOCAL);
  const env = { ...process.env, CLAUDE_PROJECT_DIR: d };
  const inicio = spawnSync('sh', ['-c', hooks.SessionStart[0].hooks[0].command], { env, encoding: 'utf8' });
  assert.match(inicio.stdout, /0 ações abertas/);
  const entrada = JSON.stringify({ tool_name: 'Bash', tool_input: { command: 'git push' }, cwd: d });
  const trava = spawnSync('sh', ['-c', hooks.PreToolUse[0].hooks[0].command], { env, input: entrada, encoding: 'utf8' });
  assert.equal(JSON.parse(trava.stdout).hookSpecificOutput.permissionDecision, 'ask');
  assert.equal(git(d, 'status', '--porcelain'), '');
});

test('permissões: consultar é livre, decidir pela pessoa pergunta', (t) => {
  const d = pasta(t);
  rodar(d, ['init']);
  const p = lerJson(d, LOCAL).permissions;
  for (const c of ['list', 'status', 'validate']) assert.ok(p.allow.includes(`Bash(.fdetools/fde squad ${c}:*)`), c);
  assert.ok(p.allow.includes('Bash(.fdetools/fde board:*)'));
  for (const c of ['approve', 'reject', 'aprovar', 'rejeitar']) assert.ok(p.ask.includes(`Bash(.fdetools/fde squad ${c}:*)`), c);
  assert.ok(![...p.allow, ...p.ask].some((r) => /rodar|continuar|run|continue/.test(r)));
});

test('compartilhado não versiona as cópias de trabalho das construções', (t) => {
  const d = projeto(t); rodar(d, ['init', '--shared']);
  escrever(d, '.fdetools/arvores/e1/a.txt', 'x');
  assert.doesNotMatch(git(d, 'status', '--porcelain', '-uall'), /arvores/);
});
