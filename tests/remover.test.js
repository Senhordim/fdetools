import assert from 'node:assert/strict';
import fs from 'node:fs';
import path from 'node:path';
import test from 'node:test';
import { escrever, existe, git, ler, lerJson, pasta, projeto, retrato, rodar } from './apoio.js';

const LOCAL = '.claude/settings.local.json';

test('remover devolve a configuração, inclusive o que mudou depois do init', (t) => {
  const d = pasta(t);
  escrever(d, LOCAL, { model: 'opus', permissions: { allow: ['Bash(ls)'] } });
  rodar(d, ['init']);
  const c = lerJson(d, LOCAL);
  c.model = 'sonnet';
  c.permissions.allow.push('Bash(pwd)');
  escrever(d, LOCAL, c);
  assert.equal(rodar(d, ['remover']).codigo, 0);
  assert.deepEqual(lerJson(d, LOCAL), { model: 'sonnet', permissions: { allow: ['Bash(ls)', 'Bash(pwd)'] } });
});

test('remover sem nada da pessoa não deixa rastro fora de .fdetools', (t) => {
  const d = projeto(t);
  rodar(d, ['init']);
  const r = rodar(d, ['remover']);
  assert.equal(r.codigo, 0, r.texto);
  assert.ok(!existe(d, '.claude'));
  assert.doesNotMatch(ler(d, '.git/info/exclude'), /fdetools/);
  assert.equal(git(d, 'status', '--porcelain'), '');
  assert.deepEqual(fs.readdirSync(path.join(d, '.fdetools')).sort(), ['.gitignore', 'execucoes', 'registros']);
});

test('remover mantém registros, execuções, squads e alterações da pessoa', (t) => {
  const d = pasta(t); rodar(d, ['init']);
  const meus = ['.fdetools/registros/projeto.md', '.fdetools/execucoes/x/estado.json',
    '.fdetools/squads/minha/squad.json', '.claude/skills/fde-dia/SKILL.md', '.claude/skills/minha/SKILL.md'];
  for (const m of meus) escrever(d, m, 'meu');
  const r = rodar(d, ['remover']);
  for (const m of meus) assert.equal(ler(d, m), 'meu', m);
  assert.match(r.texto, /\.fdetools\/registros/);
  assert.match(r.texto, /fde-dia/);
  assert.ok(!existe(d, '.fdetools/motor'));
});

test('init depois de remover recupera os registros', (t) => {
  const d = pasta(t); rodar(d, ['init']);
  escrever(d, '.fdetools/registros/projeto.md', 'meu');
  rodar(d, ['remover']);
  const r = rodar(d, ['init']);
  assert.equal(r.codigo, 0, r.texto);
  assert.equal(ler(d, '.fdetools/registros/projeto.md'), 'meu');
});

test('remover sem instalação recusa', (t) => {
  const d = pasta(t); const antes = retrato(d);
  assert.equal(rodar(d, ['remover']).codigo, 1);
  assert.equal(retrato(d), antes);
});

test('remover recusa com construção em aberto', (t) => {
  const d = pasta(t); rodar(d, ['init']);
  escrever(d, '.fdetools/arvores/e1/a.txt', 'x');
  const r = rodar(d, ['remover']);
  assert.equal(r.codigo, 1);
  assert.match(r.texto, /e1/);
  assert.ok(existe(d, '.fdetools/manifesto.json'));
});
